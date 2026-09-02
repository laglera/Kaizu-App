"""Strava: el único proveedor de actividad que se puede leer desde un servidor web.

OAuth 2.0 con `activity:read`, que es el permiso mínimo que sirve: lee las actividades que
la persona ya tiene, no escribe nada y no toca las privadas de otros. No se pide
`activity:read_all` a propósito —incluye las actividades marcadas como privadas— porque
para dar por cumplido un hábito de correr no hace falta ver lo que alguien decidió
esconder.

**Inerte sin credenciales.** Sin `STRAVA_CLIENT_ID` y `STRAVA_CLIENT_SECRET`, `activo()`
devuelve `False`, la aplicación no ofrece conectar nada y el resto funciona igual, como
Sentry sin DSN o el push sin VAPID.

**Lo que se pide y lo que se guarda no es lo mismo.** La API devuelve el recorrido
completo, el mapa codificado y las pulsaciones; de todo eso aquí solo salen deporte,
comienzo, duración y distancia (ADR-024).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from app.integrations.base import (
    ActividadExterna,
    Credenciales,
    CredencialesRechazadasError,
)
from app.integrations.base import IntegracionError as Error

logger = logging.getLogger(__name__)

AUTORIZAR_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
DEAUTORIZAR_URL = "https://www.strava.com/oauth/deauthorize"
ACTIVIDADES_URL = "https://www.strava.com/api/v3/athlete/activities"

SCOPE = "activity:read"
# Diez segundos: esto corre dentro de una petición web y dentro del worker, y un proveedor
# lento no puede convertirse en una pantalla colgada.
TIMEOUT = 10.0


def activo() -> bool:
    return bool(settings.STRAVA_CLIENT_ID and settings.STRAVA_CLIENT_SECRET)


def url_de_autorizacion(state: str, redirect_uri: str) -> str:
    """`approval_prompt=auto`: a quien ya autorizó no se le vuelve a preguntar."""
    parametros = {
        "client_id": settings.STRAVA_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": SCOPE,
        "state": state,
    }
    return f"{AUTORIZAR_URL}?{urlencode(parametros)}"


def canjear_codigo(code: str, redirect_uri: str) -> Credenciales:
    datos = _post(
        TOKEN_URL,
        {
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        },
    )
    return _credenciales(datos)


def refrescar(refresh_token: str) -> Credenciales:
    datos = _post(
        TOKEN_URL,
        {
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )
    # El refresco no devuelve el atleta: se conserva el que ya estaba guardado.
    return _credenciales(datos, cuenta_externa_id="")


def listar_actividades(
    access_token: str, desde: datetime, limite: int = 50
) -> list[ActividadExterna]:
    """Actividades empezadas después de `desde`, de la más antigua a la más reciente.

    Una sola página. Quien vuelve después de un mes fuera no recupera el mes entero, y es
    deliberado: esos días ya se cerraron y registrarlos ahora reescribiría un HP y una
    racha que ya se contaron (ADR-016, un día se cierra una vez y no se reabre).
    """
    with httpx.Client(timeout=TIMEOUT) as cliente:
        respuesta = cliente.get(
            ACTIVIDADES_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            params={"after": int(desde.timestamp()), "per_page": min(limite, 200)},
        )
    _exigir_ok(respuesta)

    actividades = []
    for cruda in respuesta.json():
        try:
            actividades.append(_actividad(cruda))
        except (KeyError, TypeError, ValueError):
            # Una actividad con forma rara no puede tumbar la importación de las demás.
            logger.warning("Actividad de Strava ilegible", extra={"id": cruda.get("id")})
    return actividades


def desconectar(access_token: str) -> None:
    _post(DEAUTORIZAR_URL, {"access_token": access_token})


# --- Traducción ---


def _actividad(cruda: dict) -> ActividadExterna:
    distancia = cruda.get("distance")
    return ActividadExterna(
        externa_id=str(cruda["id"]),
        nombre=str(cruda.get("name") or "Actividad")[:120],
        # `sport_type` es el campo moderno y `type` el heredado; Strava sigue enviando los
        # dos y el segundo es más grueso ("Workout" donde el primero dice "WeightTraining").
        deporte=str(cruda.get("sport_type") or cruda.get("type") or "Desconocido")[:40],
        comienzo=datetime.fromisoformat(str(cruda["start_date"]).replace("Z", "+00:00")),
        # `moving_time` y no `elapsed_time`: el segundo incluye la parada de media hora en
        # la cafetería, y un hábito de "30 minutos corriendo" no se cumple sentado.
        duracion_segundos=int(cruda.get("moving_time") or 0),
        distancia_metros=Decimal(str(distancia)) if distancia is not None else None,
    )


def _credenciales(datos: dict, cuenta_externa_id: str | None = None) -> Credenciales:
    atleta = datos.get("athlete") or {}
    return Credenciales(
        access_token=str(datos["access_token"]),
        refresh_token=str(datos["refresh_token"]),
        expira_en=datetime.fromtimestamp(int(datos["expires_at"]), tz=UTC),
        cuenta_externa_id=(
            cuenta_externa_id if cuenta_externa_id is not None else str(atleta.get("id") or "")
        ),
        scope=datos.get("scope"),
    )


# --- Transporte ---


def _post(url: str, datos: dict) -> dict:
    with httpx.Client(timeout=TIMEOUT) as cliente:
        respuesta = cliente.post(url, data=datos)
    _exigir_ok(respuesta)
    return respuesta.json() if respuesta.content else {}


def _exigir_ok(respuesta: httpx.Response) -> None:
    """Traduce el código HTTP a las dos únicas categorías que cambian qué se hace.

    401 y 403 significan "esta conexión ya no vale" y llevan a pedirle a la persona que
    reconecte; cualquier otro fallo —incluido el 429 de haber gastado la cuota— es
    transitorio y se reintenta en la siguiente pasada.
    """
    if respuesta.status_code in (401, 403):
        raise CredencialesRechazadasError(
            f"Strava rechazó las credenciales ({respuesta.status_code})"
        )
    if respuesta.status_code >= 400:
        raise Error(f"Strava respondió {respuesta.status_code}")
