"""Health checks.

`/health` es superficial (lo consulta el balanceador cada pocos segundos); `/health/ready`
comprueba la dependencia crítica —la base de datos— y es el que decide si una réplica
recibe tráfico.
"""

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlmodel import Session

from app.core.config import settings
from app.db.session import get_session
from app.schemas.common import HealthResponse, ReadyResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", env=settings.ENV, app=settings.APP_NAME)


@router.get("/health/ready", response_model=ReadyResponse)
def ready(response: Response, session: Session = Depends(get_session)) -> ReadyResponse:
    try:
        session.exec(text("SELECT 1"))  # type: ignore[call-overload]
        database = True
    except Exception:  # noqa: BLE001
        logger.warning("Base de datos no disponible", exc_info=True)
        database = False
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadyResponse(status="ok" if database else "degraded", database=database)
