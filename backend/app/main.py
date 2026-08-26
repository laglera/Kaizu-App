"""Punto de entrada de la API de Kaizu."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analytics.client import init_analytics, shutdown_analytics
from app.core.config import settings
from app.core.logging import setup_logging
from app.routers import health, meta

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(meta.router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {"app": settings.APP_NAME, "version": "0.1.0", "docs": "/docs"}
