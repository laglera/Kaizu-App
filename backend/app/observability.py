"""Monitorización de errores (Sentry).

Se inicializa solo si hay DSN: en local y en los tests no se envía nada a ningún sitio, y
`sentry-sdk` es una dependencia opcional que puede no estar instalada.

**Qué no viaja a Sentry**: `send_default_pii=False` deja fuera cabeceras, cookies y
cuerpos. En un producto que maneja fotos que pueden ser dato de salud, un `Authorization`
o un cuerpo `multipart` en una traza de error es una brecha de datos con forma de informe
de fallo. Lo que sí se envía es el `user_id`, que basta para reproducir el problema y no
identifica a nadie fuera de la base de datos.
"""

from __future__ import annotations

import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


def init_sentry() -> None:
    if not settings.SENTRY_DSN:
        logger.info("Sentry deshabilitado (sin DSN)")
        return
    try:
        import sentry_sdk
    except ImportError:  # pragma: no cover
        logger.warning("SENTRY_DSN configurado pero sentry-sdk no está instalado")
        return

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENV,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,
        # Un fallo del cierre de día es el más caro del sistema y el que menos se ve: pasa
        # de madrugada, en un proceso sin nadie mirando. Marcar la traza con el nombre del
        # job permite alertar sobre él en concreto.
        max_breadcrumbs=30,
    )
    logger.info("Sentry inicializado", extra={"env": settings.ENV})
