"""Aplausos sobre la evidencia ajena, sin decidir quién puede verla.

Existe porque desde la Fase 3 hay dos caminos hasta la misma acción —la evidencia del
compañero y la de alguien del clan— y la lógica de aplaudir es idéntica en los dos: la
única diferencia es qué frontera de visibilidad hay que cruzar antes.

**Quien llama comprueba el permiso; aquí solo se escribe.** Es la única forma de que la
regla del compañero (`buddy.exigir_companeros`) y la del clan (`clanes.exigir_mismo_clan`)
sigan siendo distintas sin duplicar el `INSERT`, el contador y la notificación.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.habit_log import HabitLog
from app.models.reaction import APLAUSO, Reaction
from app.models.user import User
from app.services import notifications


def aplaudir(session: Session, user: User, log: HabitLog, autor: User) -> int:
    """Aplaude una evidencia ya autorizada. Devuelve el total de aplausos."""
    if _aplauso_de(session, user, log) is None:
        session.add(Reaction(habit_log_id=log.id, user_id=user.id, tipo=APLAUSO))
        session.commit()
        notifications.buddy_reaccion(session, autor, user, log.id)
        session.refresh(log)
    return len(log.reacciones)


def quitar_aplauso(session: Session, user: User, log: HabitLog) -> int:
    reaccion = _aplauso_de(session, user, log)
    if reaccion is not None:
        session.delete(reaccion)
        session.commit()
    session.refresh(log)
    return len(log.reacciones)


def _aplauso_de(session: Session, user: User, log: HabitLog) -> Reaction | None:
    return session.exec(
        select(Reaction).where(
            Reaction.habit_log_id == log.id,
            Reaction.user_id == user.id,
            Reaction.tipo == APLAUSO,
        )
    ).first()
