"""Configuración pública que el frontend necesita conocer.

Los límites se sirven desde el backend en lugar de duplicarse en el cliente: cambiarlos no
debe exigir un despliegue del frontend.
"""

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.common import MediaLimitsResponse

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/media-limits", response_model=MediaLimitsResponse)
def media_limits() -> MediaLimitsResponse:
    return MediaLimitsResponse(
        max_photo_bytes=settings.MAX_PHOTO_BYTES,
        max_video_bytes=settings.MAX_VIDEO_BYTES,
        max_video_seconds=settings.MAX_VIDEO_SECONDS,
        evidence_retention_days=settings.EVIDENCE_RETENTION_DAYS,
        min_signup_age=settings.MIN_SIGNUP_AGE,
    )
