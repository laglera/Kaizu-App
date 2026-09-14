"""Entrar con Google: OpenID Connect, solo identidad (Fase 7, ADR-035).

Se pide `openid email profile` y nada más. Kaizu no llama a ninguna API de Google después
del vaivén, así que no se pide token de refresco, no se guarda ningún token del proveedor
y no hay nada que cifrar: se canjea el código, se lee quién es la persona y se tira. Es la
diferencia con una integración de datos, donde la credencial se conserva porque hay que volver a
consultar cada hora.

**Inerte sin credenciales.** Sin `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`, `activo()`
devuelve `False`, el botón no se pinta y el resto funciona igual, como Sentry sin DSN.

**El `id_token` se verifica aunque venga por canal directo.** El código se canjea de
servidor a servidor contra `oauth2.googleapis.com`, así que la especificación permitiría
saltarse la comprobación de firma. No se hace: la corrección quedaría dependiendo de que
nadie mueva nunca este código a un flujo donde el token llegue por el navegador, y esa
clase de suposición no sobrevive a un refactor. Se comprueban firma, emisor, destinatario,
caducidad y `nonce`.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from jose import JWTError, jwt

from app.core.config import settings

logger = logging.getLogger(__name__)

AUTORIZAR_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"

# Los dos emisores que Google usa indistintamente en sus `id_token`. Aceptar solo uno de
# ellos produce un fallo intermitente imposible de reproducir.
EMISORES = ("https://accounts.google.com", "accounts.google.com")

SCOPE = "openid email profile"
TIMEOUT = 10.0
# Google rota sus claves de firma cada pocos días y publica las nuevas con antelación. Una
# hora de caché evita una petición extra en cada login sin llegar tarde a una rotación.
JWKS_TTL_SEGUNDOS = 3600


class GoogleError(RuntimeError):
    """Google no ha respondido o ha respondido algo que no se puede usar."""


@dataclass(frozen=True, slots=True)
class IdentidadGoogle:
    """Lo único que se extrae del `id_token`.

    No se guarda la foto de perfil que Google ofrece: el avatar de Kaizu vive en su propio
    bucket y se firma en cada lectura (ADR-003), y una URL de terceros en la interfaz es un
    dato de navegación que se manda a Google en cada pintado.
    """

    sub: str
    email: str
    email_verificado: bool
    nombre: str | None


def activo() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def url_de_autorizacion(state: str, nonce: str, redirect_uri: str) -> str:
    """A dónde mandar el navegador para que la persona dé su permiso.

    - `access_type=online`: no se pide token de refresco porque no hay nada que consultar
      después. Pedir permisos que no se van a usar es la forma más barata de asustar.
    - `prompt=select_account`: quien tiene varias cuentas de Google elige con cuál entra en
      lugar de que se decida por él la que tenga abierta.
    """
    parametros = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "online",
        "prompt": "select_account",
        "state": state,
        "nonce": nonce,
    }
    return f"{AUTORIZAR_URL}?{urlencode(parametros)}"


def canjear_codigo(code: str, redirect_uri: str, nonce: str) -> IdentidadGoogle:
    """Cambia el código por la identidad. Lanza `GoogleError` si algo no cuadra."""
    datos = _post(
        TOKEN_URL,
        {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
    )
    id_token = datos.get("id_token")
    if not id_token:
        raise GoogleError("La respuesta de Google no trae id_token")
    return identidad_desde_id_token(str(id_token), nonce)


def identidad_desde_id_token(id_token: str, nonce: str) -> IdentidadGoogle:
    try:
        claims = jwt.decode(
            id_token,
            _jwks(),
            algorithms=["RS256"],
            audience=settings.GOOGLE_CLIENT_ID,
            issuer=EMISORES,
        )
    except JWTError as exc:
        raise GoogleError(f"El id_token de Google no es válido: {exc}") from exc

    # El `nonce` es lo que ata este token a esta petición concreta. Sin comprobarlo, un
    # id_token válido capturado en otro sitio serviría para entrar aquí.
    if claims.get("nonce") != nonce:
        raise GoogleError("El id_token no corresponde a esta petición")

    sub = str(claims.get("sub") or "")
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email:
        raise GoogleError("El id_token no identifica a nadie")

    return IdentidadGoogle(
        sub=sub,
        email=email,
        # Google lo manda como booleano o como la cadena "true" según el cliente, y
        # `str(True).lower()` cubre los dos casos con una sola comparación.
        email_verificado=str(claims.get("email_verified", "")).lower() == "true",
        nombre=(str(claims["name"])[:40] if claims.get("name") else None),
    )


# --- Claves de firma ---

_jwks_cache: tuple[float, dict] | None = None


def _jwks() -> dict:
    """Las claves públicas de Google, cacheadas una hora.

    No se usa `lru_cache`: haría falta invalidarla a mano en cada rotación y el proceso
    vive semanas. Con la marca de tiempo, la caducidad es explícita y se ve aquí.
    """
    global _jwks_cache  # noqa: PLW0603
    ahora = time.monotonic()
    if _jwks_cache is not None and ahora - _jwks_cache[0] < JWKS_TTL_SEGUNDOS:
        return _jwks_cache[1]
    try:
        with httpx.Client(timeout=TIMEOUT) as cliente:
            respuesta = cliente.get(CERTS_URL)
        respuesta.raise_for_status()
        claves = respuesta.json()
    except (httpx.HTTPError, ValueError) as exc:
        if _jwks_cache is not None:
            # Google caído no puede dejar sin entrar a quien ya tenía las claves en
            # memoria: se sigue con las anteriores, que aún son válidas.
            logger.warning("No se han podido refrescar las claves de Google: %s", exc)
            return _jwks_cache[1]
        raise GoogleError("No se han podido leer las claves de firma de Google") from exc
    _jwks_cache = (ahora, claves)
    return claves


def olvidar_claves() -> None:
    """Vacía la caché de claves. La usan los tests; en producción no hace falta."""
    global _jwks_cache  # noqa: PLW0603
    _jwks_cache = None


# --- Transporte ---


def _post(url: str, datos: dict) -> dict:
    try:
        with httpx.Client(timeout=TIMEOUT) as cliente:
            respuesta = cliente.post(url, data=datos)
    except httpx.HTTPError as exc:
        raise GoogleError(f"No se ha podido contactar con Google: {exc}") from exc
    if respuesta.status_code >= 400:
        # El cuerpo del error de Google trae el motivo (`invalid_grant` cuando el código
        # ya se usó o caducó) y no lleva nada sensible: se registra para poder depurar.
        logger.warning(
            "Google respondió %s al canjear el código: %s",
            respuesta.status_code,
            respuesta.text[:200],
        )
        raise GoogleError(f"Google respondió {respuesta.status_code}")
    return respuesta.json() if respuesta.content else {}
