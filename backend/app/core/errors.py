"""Errores de dominio.

Los servicios lanzan estos y no `HTTPException`: así la lógica de negocio no depende de
FastAPI y se puede probar llamando a la función, sin cliente HTTP. `app.main` registra un
manejador que los traduce a respuestas.

Todos llevan un `code` estable además del mensaje: el mensaje es para la persona y puede
reescribirse, el código es lo que el frontend puede comparar sin romperse al cambiar la
redacción.
"""

from __future__ import annotations


class KaizuError(Exception):
    status_code: int = 400
    code: str = "error"

    def __init__(self, detail: str, code: str | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if code is not None:
            self.code = code


class BadRequestError(KaizuError):
    status_code = 400
    code = "bad_request"


class UnauthorizedError(KaizuError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(KaizuError):
    status_code = 403
    code = "forbidden"


class NotFoundError(KaizuError):
    status_code = 404
    code = "not_found"


class ConflictError(KaizuError):
    status_code = 409
    code = "conflict"


class TooManyRequestsError(KaizuError):
    status_code = 429
    code = "too_many_requests"

    def __init__(
        self, detail: str, code: str | None = None, retry_after: int | None = None
    ) -> None:
        super().__init__(detail, code)
        # Segundos que faltan para poder reintentar. Viaja a la cabecera `Retry-After`,
        # que es lo que un cliente educado —y cualquier navegador— sabe leer sin que
        # nadie le explique nuestro JSON.
        self.retry_after = retry_after
