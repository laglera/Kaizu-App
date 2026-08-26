"""Envoltorio de PostHog (hosting UE).

Deshabilitado por defecto: sin `POSTHOG_API_KEY` y `ANALYTICS_ENABLED` las llamadas son
no-ops, de forma que los tests y el entorno local no envían nada a ningún sitio.
"""

from __future__ import annotations

import logging
from typing import Any

from app.analytics.events import Event
from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Any = None


def init_analytics() -> None:
    global _client
    if not (settings.ANALYTICS_ENABLED and settings.POSTHOG_API_KEY):
        logger.info("Analítica deshabilitada")
        return
    from posthog import Posthog

    _client = Posthog(project_api_key=settings.POSTHOG_API_KEY, host=settings.POSTHOG_HOST)
    logger.info("Analítica inicializada", extra={"host": settings.POSTHOG_HOST})


def capture(event: Event, distinct_id: str, properties: dict[str, Any] | None = None) -> None:
    """Registra un evento de producto. No lanza nunca: la analítica no tumba un request."""
    if _client is None:
        logger.debug("Evento descartado (analítica off)", extra={"event": str(event)})
        return
    try:
        _client.capture(distinct_id=distinct_id, event=str(event), properties=properties or {})
    except Exception:  # noqa: BLE001
        logger.warning("Fallo al enviar evento", extra={"event": str(event)}, exc_info=True)


def shutdown_analytics() -> None:
    if _client is not None:
        _client.shutdown()
