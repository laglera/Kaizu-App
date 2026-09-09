"""Disparador externo del worker (ADR-041).

Una sola ruta, `POST /cron/tick`, que ejecuta lo que el planificador haría en una hora.
Existe para los despliegues sin proceso en segundo plano, donde la alternativa no es un
worker peor sino ninguno.

**Sin `CRON_SECRET_KEY` responde 404**, indistinguible de una ruta que no existe. Es la
misma postura que con Stripe o Google —sin credencial, la función no se ofrece— y aquí
además evita anunciar a quien pasa por delante que hay un endpoint esperando una clave
detrás del cual está el cierre de día.

**La clave se compara en tiempo constante** y se pide de 32 caracteres para arriba. Quien
la tenga puede provocar daño, curación y avance de rachas a destiempo para todo el mundo a
la vez: no es una clave de conveniencia.
"""

from __future__ import annotations

import logging
import secrets

from fastapi import APIRouter, Header

from app.core.config import settings
from app.core.errors import NotFoundError, UnauthorizedError
from app.schemas.cron import TickOut
from app.worker import tick as tick_worker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cron", tags=["cron"])


@router.post("/tick", response_model=TickOut)
def tick(x_cron_key: str = Header(default="", alias="X-Cron-Key")) -> TickOut:
    """Ejecuta un tick del worker: cierre de día, recordatorios, purga y lo demás.

    Es síncrono a propósito, aunque tarde. Responder 202 y seguir por detrás dejaría al
    cron sin forma de saber si el cierre de día llegó a ocurrir, y el fallo que este
    endpoint existe para evitar —que no pase nada y nadie se entere— es exactamente ese.
    """
    if not settings.cron_habilitado:
        # 404 y no 403: para quien pregunta sin saber, esta ruta no existe.
        raise NotFoundError("No existe", code="not_found")
    if not secrets.compare_digest(x_cron_key, settings.CRON_SECRET_KEY):
        logger.warning("Tick rechazado: clave incorrecta")
        raise UnauthorizedError("Clave de cron no válida", code="cron_key_invalida")
    return TickOut(**tick_worker.ejecutar())  # type: ignore[arg-type]
