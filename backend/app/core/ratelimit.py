"""Límite de peticiones en el borde (Fase 8, ADR-036).

Kaizu ya tenía frenos de dominio —seis mensajes por hora en el tablón, un cierre de día
por día— pero todos comparten un supuesto: que hay una sesión detrás. Los endpoints que
más importa proteger son justo los que no la tienen todavía. Entrar, registrarse y pedir
un restablecimiento se pueden llamar sin credenciales, y sin un contador delante, un
script prueba diez mil contraseñas o manda diez mil correos a un buzón ajeno usando el
servidor de correo de Kaizu como altavoz.

Tres decisiones que este módulo toma y conviene tener escritas:

1. **El contador vive en memoria del proceso**, no en Redis. Es la misma postura que el
   resto del proyecto —no contratar nada que todavía no haga falta— y tiene una
   consecuencia honesta: con N procesos web, el límite efectivo es N veces el configurado,
   porque cada uno cuenta lo suyo. Sigue sirviendo para lo que se pone: nadie prueba
   contraseñas a mano a 200 por minuto. El día que haya varias réplicas y el número tenga
   que ser exacto, se implementa `_ContadorRedis` con la misma interfaz y se cambia
   `RATE_LIMIT_BACKEND`; nada más del código cambia, igual que con la moderación.
2. **Se cuenta por IP, y por correo solo donde el daño es el correo.** Limitar el login
   por dirección de correo parece más fino y es peor: le regala a cualquiera la forma de
   dejar fuera de su cuenta a otra persona sin más que fallar la contraseña unas cuantas
   veces. En `forgot-password` sí se cuenta por correo, porque ahí lo que se está
   racionando no es el acceso de nadie sino cuántos mensajes puede provocar un extraño
   hacia un buzón que no es suyo.
3. **La memoria está acotada a propósito.** Un diccionario que crece con cada IP nueva es
   el mismo problema que se quiere evitar, solo que en el servidor. Al llegar al tope se
   purga lo caducado y, si aún no baja, se vacía entero: preferimos un hueco de unos
   segundos en el conteo a un proceso muerto por memoria.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass

from fastapi import Request

from app.core.config import settings
from app.core.errors import TooManyRequestsError

logger = logging.getLogger(__name__)

# Tope de claves distintas vivas a la vez. 20.000 IPs con una cola corta cada una son unos
# pocos MB; el número está para que exista un techo, no por ser exacto.
_MAX_CLAVES = 20_000


@dataclass(frozen=True, slots=True)
class Regla:
    """Cuántas peticiones se permiten en cuánto tiempo, y qué se le dice a quien se pasa."""

    peticiones: int
    ventana_segundos: int
    mensaje: str
    code: str


# Los números no son universales: cada uno responde a qué cuesta la petición y a cuántas
# veces la repite de verdad una persona.
REGLAS: dict[str, Regla] = {
    # Diez intentos por cada cinco minutos dejan sitio a equivocarse varias veces y a
    # probar el gestor de contraseñas, y convierten un ataque de diccionario en una espera
    # de años.
    "login": Regla(10, 300, "Demasiados intentos. Espera unos minutos.", "demasiados_intentos"),
    # Registrarse cinco veces en una hora desde la misma IP no es una persona.
    "signup": Regla(
        5, 3600, "Demasiadas cuentas nuevas desde aquí. Espera un rato.", "demasiadas_cuentas"
    ),
    # El correo sale gratis para quien lo pide y lo paga el proyecto: el que manda aquí no
    # es el coste de CPU sino la reputación del remitente.
    "forgot_password": Regla(
        5,
        3600,
        "Ya has pedido varios correos. Revisa la bandeja de entrada.",
        "demasiadas_peticiones",
    ),
    "reset_password": Regla(
        10, 3600, "Demasiados intentos. Pide un enlace nuevo.", "demasiados_intentos"
    ),
    # Los tokens de verificación son largos y aleatorios; el límite está para que probarlos
    # a ciegas no salga a cuenta.
    "verify_email": Regla(
        20, 3600, "Demasiados intentos. Pide un correo nuevo.", "demasiados_intentos"
    ),
    # Refrescar es legítimo y frecuente —cada media hora por pestaña abierta—, pero un
    # refresco válido no se pide sesenta veces en un minuto.
    "refresh": Regla(60, 300, "Demasiadas peticiones. Espera un momento.", "demasiadas_peticiones"),
    # El vaivén de Google: canjear un código es una llamada saliente a Google por cada
    # intento, así que el límite protege también su cuota.
    "google": Regla(20, 300, "Demasiados intentos. Espera un momento.", "demasiadas_peticiones"),
    # Subir evidencia cuesta bucket, CPU de Pillow y, si está encendida, una llamada al
    # modelo de visión. Se cuenta por cuenta y no por IP: un piso compartido sale por una
    # sola IP y no tiene por qué compartir cupo.
    "subida": Regla(
        60, 3600, "Has subido muchos archivos seguidos. Espera un poco.", "demasiadas_subidas"
    ),
    # Techo general por IP para todo lo demás. Generoso a propósito: no está para afinar
    # nada, sino para que ninguna ruta quede del todo a la intemperie por olvido.
    "global": Regla(300, 60, "Demasiadas peticiones. Espera un momento.", "demasiadas_peticiones"),
}


class _ContadorEnMemoria:
    """Ventana deslizante: guarda las marcas de tiempo de cada clave y descarta las viejas.

    Deslizante y no fija porque una ventana fija permite el doble del límite a caballo
    entre dos: diez intentos al final de una y diez al principio de la siguiente.
    """

    def __init__(self) -> None:
        self._marcas: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def consumir(self, clave: str, regla: Regla, ahora: float) -> float | None:
        """Registra una petición. Devuelve los segundos que faltan si se pasa del límite."""
        with self._lock:
            if len(self._marcas) >= _MAX_CLAVES and clave not in self._marcas:
                self._podar(ahora)
            cola = self._marcas.setdefault(clave, deque())
            limite_inferior = ahora - regla.ventana_segundos
            while cola and cola[0] <= limite_inferior:
                cola.popleft()
            if len(cola) >= regla.peticiones:
                return max(1.0, cola[0] + regla.ventana_segundos - ahora)
            cola.append(ahora)
            return None

    def _podar(self, ahora: float) -> None:
        """Se llama con el lock tomado."""
        ventana_maxima = max(r.ventana_segundos for r in REGLAS.values())
        limite_inferior = ahora - ventana_maxima
        self._marcas = {
            clave: cola
            for clave, cola in self._marcas.items()
            if cola and cola[-1] > limite_inferior
        }
        if len(self._marcas) >= _MAX_CLAVES:
            logger.warning(
                "El contador de peticiones se ha llenado y se vacía entero",
                extra={"claves": len(self._marcas)},
            )
            self._marcas = {}

    def reiniciar(self) -> None:
        with self._lock:
            self._marcas = {}


_contador = _ContadorEnMemoria()


def reiniciar() -> None:
    """Vacía el contador. Para los tests, y para el arranque de un proceso reciclado."""
    _contador.reiniciar()


def ip_del_cliente(request: Request) -> str:
    """De quién es esta petición.

    Detrás de un proxy, `request.client.host` es el proxy y todas las peticiones del mundo
    comparten IP: el límite dejaría fuera a todo el mundo a la vez. La dirección real está
    en `X-Forwarded-For`, que **la escribe quien sea** —incluido el atacante— así que solo
    se puede leer contando saltos desde la derecha: los últimos `TRUSTED_PROXY_HOPS`
    valores los ha puesto infraestructura propia, y el inmediatamente anterior es el
    primero que no ha podido falsificar el cliente. Con 0 saltos no se mira la cabecera en
    absoluto, que es lo correcto en local y lo seguro por defecto.
    """
    saltos = settings.TRUSTED_PROXY_HOPS
    if saltos > 0:
        reenviada = request.headers.get("x-forwarded-for", "")
        partes = [p.strip() for p in reenviada.split(",") if p.strip()]
        if len(partes) >= saltos:
            return partes[-saltos]
    return request.client.host if request.client else "desconocida"


def consumir(nombre: str, sujeto: str, ahora: float | None = None) -> None:
    """Cuenta una petición del `sujeto` contra la regla `nombre`; lanza 429 si se pasa.

    El sujeto es una IP o un identificador de cuenta según la regla, y va en la clave para
    que dos reglas distintas no compartan cupo.
    """
    if not settings.RATE_LIMIT_ENABLED or settings.RATE_LIMIT_BACKEND == "ninguno":
        return
    regla = REGLAS[nombre]
    espera = _contador.consumir(
        f"{nombre}:{sujeto}", regla, ahora if ahora is not None else time.monotonic()
    )
    if espera is None:
        return
    logger.info("Límite de peticiones alcanzado", extra={"regla": nombre})
    raise TooManyRequestsError(regla.mensaje, code=regla.code, retry_after=int(espera))


def limite(nombre: str):  # noqa: ANN201 — es una dependencia de FastAPI
    """Dependencia que aplica una regla por IP a un endpoint concreto.

    Se declara en `dependencies=[...]` y no como parámetro porque no aporta ningún valor a
    la función: o deja pasar, o corta antes de que el endpoint llegue a ejecutarse.
    """

    def dependencia(request: Request) -> None:
        consumir(nombre, ip_del_cliente(request))

    return dependencia
