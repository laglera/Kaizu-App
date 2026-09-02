"""Aplicar el dictamen de plausibilidad a la evidencia del día (Fase 4, tarea 4).

`services/plausibilidad.py` decide; esto es lo que hace la base de datos con esa decisión,
y por eso está separado: la parte que habla con un tercero no sabe nada de logs, y la que
mueve estados no sabe nada de modelos de visión.

**A quién se mira**: evidencia con foto, del día en curso, aprobada, sin dictamen todavía y
de alguien que ha dado su consentimiento. Nada de recorrer el histórico: una foto de hace
tres semanas pertenece a un día cerrado, y marcarla ahora no cambiaría nada de lo que ya
pasó.

**Qué se hace con cada resultado**:

- **plausible** → se anota y no pasa nada más. Anotarlo importa: distingue "la miró y le
  pareció bien" de "nadie la ha mirado", que es lo que el moderador necesita saber.
- **dudosa** → a la cola de revisión humana, con el motivo. El día **sigue contando**
  mientras tanto (`cuenta_como_cumplido` incluye lo que está en revisión).
- **no evaluada** → no se toca nada y se reintentará. Un proveedor caído no es un veredicto.

**Lo que nunca pasa**: que la IA rechace una evidencia, revoque XP o rompa una racha. Eso
lo hace una persona desde el panel de moderación, o nadie.
"""

from __future__ import annotations

import logging

from sqlmodel import Session, col, select

from app.core.time import local_today
from app.db.types import utcnow
from app.models.enums import EvidenceType, LogStatus, ModerationFlag, VeredictoIA
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.user import User
from app.services import plausibilidad
from app.storage import client as storage

logger = logging.getLogger(__name__)

# Cuántas evidencias se revisan como mucho en una pasada. El freno es de coste: cada una
# es una llamada de visión, y una pasada sin tope convierte un pico de uso en una factura.
MAX_POR_PASADA = 100


def pendientes(session: Session, limite: int = MAX_POR_PASADA) -> list[HabitLog]:
    """Evidencia con foto del día en curso que aún no tiene dictamen.

    El filtro por consentimiento y por día local se hace en Python y no en SQL: "el día en
    curso" depende de la zona horaria de cada usuario, y traducir eso a un `WHERE` sería
    reimplementar `local_today` en SQL con las mismas trampas que ADR-012 evita.
    """
    candidatos = session.exec(
        select(HabitLog)
        .where(
            HabitLog.tipo_evidencia == EvidenceType.FOTO,
            HabitLog.estado == LogStatus.APROBADO,
            HabitLog.ia_veredicto == VeredictoIA.NO_EVALUADA,
            col(HabitLog.evidencia_key).is_not(None),
            col(HabitLog.evidencia_purgada_en).is_(None),
        )
        .order_by(col(HabitLog.registrado_en).desc())
        # Se traen más de los que caben: parte se descartará por consentimiento o por
        # pertenecer a un día ya cerrado.
        .limit(limite * 4)
    )

    seleccionados: list[HabitLog] = []
    for log in candidatos:
        autor = session.get(User, log.user_id)
        if autor is None or autor.consent_ia_en is None:
            continue
        if log.fecha_local != local_today(autor.timezone):
            continue
        seleccionados.append(log)
        if len(seleccionados) >= limite:
            break
    return seleccionados


def revisar(session: Session, log: HabitLog) -> VeredictoIA:
    """Pide el dictamen de una evidencia y lo aplica. Devuelve lo que salió."""
    habit = session.get(Habit, log.habit_id)
    if habit is None:  # pragma: no cover — el CASCADE lo hace imposible
        return VeredictoIA.NO_EVALUADA

    try:
        imagen = storage.get_bytes(log.evidencia_key)
    except Exception:  # noqa: BLE001
        logger.warning("No se pudo leer la evidencia del bucket", extra={"log_id": log.id})
        return VeredictoIA.NO_EVALUADA

    dictamen = plausibilidad.evaluar(imagen, "image/jpeg", habit.criterio_exito)
    if dictamen.veredicto is VeredictoIA.NO_EVALUADA:
        # Ni se anota: la siguiente pasada lo volverá a intentar.
        return VeredictoIA.NO_EVALUADA

    log.ia_veredicto = dictamen.veredicto
    log.ia_motivo = dictamen.motivo
    log.ia_revisada_en = utcnow()

    if dictamen.veredicto is VeredictoIA.DUDOSA and log.estado is LogStatus.APROBADO:
        # A la cola humana, sin tocar XP ni HP: el día sigue contando hasta que alguien
        # con criterio mire la foto.
        log.estado = LogStatus.EN_REVISION
        log.motivo_revision = ModerationFlag.IMPLAUSIBLE
        logger.info("Evidencia marcada como dudosa por la IA", extra={"log_id": log.id})

    session.add(log)
    session.commit()
    return dictamen.veredicto


def revisar_pendientes(session: Session, limite: int = MAX_POR_PASADA) -> int:
    """Revisa lo que haya pendiente. Devuelve cuántas evidencias se marcaron como dudosas."""
    if not plausibilidad.disponible():
        return 0

    marcadas = 0
    for log in pendientes(session, limite):
        try:
            if revisar(session, log) is VeredictoIA.DUDOSA:
                marcadas += 1
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Fallo al revisar la plausibilidad", extra={"log_id": log.id})
    return marcadas
