"""Punto de entrada de la API de Kaizu."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analytics.client import init_analytics, shutdown_analytics
from app.api.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.core.config import settings
from app.core.errors import KaizuError
from app.core.logging import setup_logging
from app.observability import init_sentry
from app.routers import (
    account,
    admin,
    auth,
    buddy,
    clanes,
    compartir,
    cron,
    facturacion,
    habits,
    health,
    integraciones,
    jurado,
    ligas,
    logros,
    logs,
    meta,
    notifications,
    premium,
    progress,
    propuestas,
    push,
    retos,
    sugerencias,
    tablon,
    users,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    init_sentry()
    init_analytics()
    logger.info("API arrancada", extra={"env": settings.ENV})
    yield
    shutdown_analytics()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    lifespan=lifespan,
)

# El orden importa, y se lee al revés de como se escribe: el último que se añade es el
# más externo. Queda CORS por fuera de todo —también de las respuestas que corta el
# límite de peticiones, que si no llegarían al navegador como un error de red en vez de
# como un 429 legible—, luego las cabeceras de seguridad, que así se ponen igualmente en
# esas respuestas, y el contador por dentro, donde ya se sabe la ruta.
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(KaizuError)
async def kaizu_error_handler(request: Request, exc: KaizuError) -> JSONResponse:
    """Traduce los errores de dominio a respuestas.

    El cuerpo lleva `detail` (texto para la persona) y `code` (identificador estable): el
    frontend compara el código, así que reescribir un mensaje no rompe la interfaz.
    """
    # `Retry-After` solo lo llevan los 429 que saben cuánto falta: decir "vuelve en 60
    # segundos" cuando en realidad no se sabe es peor que no decir nada.
    retry_after = getattr(exc, "retry_after", None)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": exc.code},
        headers={"Retry-After": str(retry_after)} if retry_after else None,
    )


app.include_router(health.router)
app.include_router(meta.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(users.router, prefix=settings.API_V1_PREFIX)
app.include_router(habits.router, prefix=settings.API_V1_PREFIX)
app.include_router(logs.router, prefix=settings.API_V1_PREFIX)
app.include_router(progress.router, prefix=settings.API_V1_PREFIX)
app.include_router(account.router, prefix=settings.API_V1_PREFIX)
app.include_router(buddy.router, prefix=settings.API_V1_PREFIX)
app.include_router(clanes.router, prefix=settings.API_V1_PREFIX)
app.include_router(jurado.router, prefix=settings.API_V1_PREFIX)
app.include_router(ligas.router, prefix=settings.API_V1_PREFIX)
app.include_router(retos.router, prefix=settings.API_V1_PREFIX)
app.include_router(logros.router, prefix=settings.API_V1_PREFIX)
app.include_router(compartir.router, prefix=settings.API_V1_PREFIX)
app.include_router(push.router, prefix=settings.API_V1_PREFIX)
app.include_router(tablon.router, prefix=settings.API_V1_PREFIX)
app.include_router(sugerencias.router, prefix=settings.API_V1_PREFIX)
app.include_router(integraciones.router, prefix=settings.API_V1_PREFIX)
app.include_router(propuestas.router, prefix=settings.API_V1_PREFIX)
app.include_router(premium.router, prefix=settings.API_V1_PREFIX)
app.include_router(facturacion.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
app.include_router(cron.router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {"app": settings.APP_NAME, "version": "0.1.0", "docs": "/docs"}
