"""Purga de evidencia multimedia caducada (ADR-007, DECISIONS.md §6.1).

Noventa días. Es un compromiso entre dos cosas que empujan en la misma dirección: la
minimización de datos del RGPD —no conservar fotos personales más de lo necesario— y el
coste de almacenamiento, que en un producto gratuito crece sin techo con cada usuario
activo.

**Se borra el objeto, no la fila.** El registro sobrevive con su fecha, su XP y su métrica,
porque es lo que sostiene el histórico y la boleta. Lo que desaparece es la foto. Un
`HabitLog` sin `evidencia_key` y con `evidencia_purgada_en` puesto es la diferencia entre
"no subió nada" y "lo que subió ya cumplió su retención", y la interfaz dice cuál es.

Sin este job la retención sería una frase en un documento. Es la clase de compromiso que
solo existe si hay código que lo ejecuta.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlmodel import Session, col, select

from app.core.config import settings
from app.core.time import local_today
from app.db.types import utcnow
from app.models.habit_log import HabitLog
from app.storage import client as storage

logger = logging.getLogger(__name__)


def purgar_usuario(session: Session, user, hoy: date | None = None) -> int:
    """Borra del bucket la evidencia del usuario con más de `EVIDENCE_RETENTION_DAYS`.

    Devuelve cuántos objetos se han borrado. Un fallo del bucket no marca la fila como
    purgada: mentir sobre un borrado que no ocurrió es peor que reintentarlo mañana.
    """
    hoy = hoy or local_today(user.timezone)
    limite = hoy - timedelta(days=settings.EVIDENCE_RETENTION_DAYS)
    caducados = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) < limite,
            col(HabitLog.evidencia_key).is_not(None),
            col(HabitLog.evidencia_purgada_en).is_(None),
        )
    )

    borrados = 0
    ahora = utcnow()
    for log in caducados:
        try:
            storage.delete_object(log.evidencia_key)
        except Exception:  # noqa: BLE001
            logger.warning("No se pudo purgar la evidencia", extra={"log_id": log.id})
            continue
        log.evidencia_purgada_en = ahora
        log.evidencia_key = None
        session.add(log)
        borrados += 1

    if borrados:
        session.commit()
        logger.info("Evidencia purgada", extra={"user_id": user.id, "objetos": borrados})
    return borrados
