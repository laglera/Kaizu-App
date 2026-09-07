"""Middleware transversal: cabeceras de seguridad y techo de peticiones (Fase 8).

Las dos piezas que van aquí y no en un endpoint tienen algo en común: se aplican a todo,
también a lo que todavía no está escrito. Una cabecera que hay que acordarse de poner en
cada respuesta se olvida en la primera ruta nueva, y un límite que hay que declarar
endpoint a endpoint deja abierta la que se añada mañana.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core import ratelimit
from app.core.config import settings
from app.core.errors import TooManyRequestsError

# Rutas que no cuentan contra el techo general. Las dos son tráfico automático y legítimo
# de alta frecuencia: el balanceador pregunta por la salud cada pocos segundos, y el
# webhook de la pasarela puede llegar a ráfagas y reintenta lo que se le rechaza. Un 429
# ahí no protege de nada y sí apaga la aplicación o regala una suscripción.
_SIN_TECHO = ("/health", f"{settings.API_V1_PREFIX}/stripe/webhook")

# Cabeceras que se ponen siempre. La API devuelve JSON y no ejecuta nada en el navegador,
# así que la lista es corta a propósito: la que importa de verdad —la CSP— la pone el
# frontend, que es quien sirve el HTML (ADR-037).
_CABECERAS = {
    # Sin esto, un navegador puede decidir que un JSON con contenido controlado por el
    # usuario "en realidad parece HTML" y ejecutarlo.
    "X-Content-Type-Options": "nosniff",
    # La API no se pinta dentro de un marco jamás; el clickjacking necesita justo eso.
    "X-Frame-Options": "DENY",
    # No filtrar a un tercero la URL completa de la que se viene. Las URLs de Kaizu llevan
    # códigos de invitación y de restablecimiento.
    "Referrer-Policy": "strict-origin-when-cross-origin",
    # La API no necesita cámara, micrófono ni ubicación. Declararlo cierra la puerta a que
    # un `iframe` los pida en su nombre.
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    # Respuestas de una API con datos personales: que no se queden en caches intermedias.
    "Cache-Control": "no-store",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Añade las cabeceras de seguridad a toda respuesta, incluidas las de error."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        respuesta = await call_next(request)
        for cabecera, valor in _CABECERAS.items():
            respuesta.headers.setdefault(cabecera, valor)
        if settings.HSTS_ENABLED:
            # `preload` no se pone: entrar en la lista de precarga de los navegadores es
            # fácil y salir tarda meses, y no se pide para un dominio hasta estar seguro
            # de que ningún subdominio va a necesitar HTTP.
            respuesta.headers.setdefault(
                "Strict-Transport-Security",
                f"max-age={settings.HSTS_MAX_AGE}; includeSubDomains",
            )
        return respuesta


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Techo general por IP, para que ninguna ruta quede sin contador por olvido.

    Los límites finos —login, registro, correos— van como dependencia en su endpoint, con
    números pensados para cada uno. Este es la red debajo: no distingue rutas y está
    puesto donde ninguna persona lo va a rozar.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not request.url.path.startswith(_SIN_TECHO):
            try:
                ratelimit.consumir("global", ratelimit.ip_del_cliente(request))
            except TooManyRequestsError as exc:
                # El manejador de `KaizuError` de `app.main` vive en la aplicación, y un
                # middleware corre por fuera: la excepción no llegaría hasta él, así que
                # esta es la única respuesta del proyecto que se construye a mano.
                cabeceras = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"detail": exc.detail, "code": exc.code},
                    headers=cabeceras,
                )
        return await call_next(request)
