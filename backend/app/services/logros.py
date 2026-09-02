"""Concesión de insignias: mirar el estado y repartir lo que corresponda (Fase 3, tarea 5).

El evaluador se llama desde los sitios donde algo pudo cambiar —registrar evidencia,
cerrar el día, ganar un reto, cerrar la temporada— pero **no depende de que lo llamen**:
cada métrica se calcula consultando la base de datos, así que una llamada perdida solo
retrasa la insignia hasta la siguiente, y nunca la pierde. Es la diferencia entre conceder
por evento y conceder por estado, y es lo que permite añadir logros nuevos al catálogo sin
migrar nada: la próxima evaluación los reparte a quien ya cumplía la condición.

**Nunca se retira una insignia.** Si alguien llegó a tener cien días de racha, los tuvo,
aunque hoy la racha esté a cero. Retirar logros por regresión convertiría el historial
personal en un marcador, que es justo lo que las insignias no son.
"""

from __future__ import annotations

import logging

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.achievements import CATALOGO, POR_SLUG, Logro
from app.db.types import utcnow
from app.models.achievement import UserAchievement
from app.models.challenge import Challenge
from app.models.clan import ClanMember
from app.models.day_close import DayClose
from app.models.enums import ChallengeStatus, EvidenceType, LogStatus
from app.models.habit_log import HabitLog
from app.models.peer_vote import PeerVote
from app.models.season import SeasonEntry
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)


# --- Métricas ---


def _contar(session: Session, modelo, *condiciones) -> int:  # noqa: ANN001
    return int(session.exec(select(func.count()).select_from(modelo).where(*condiciones)).one())


def metricas(session: Session, user: User) -> dict[str, int]:
    """El estado de esta persona, en las unidades que el catálogo compara.

    Se calculan todas juntas y no una por logro: catorce logros comparten ocho métricas, y
    resolverlas por separado multiplicaría por dos las consultas en el camino más caliente
    del juego, que es registrar evidencia.
    """
    dias_en_clan = 0
    membresia = session.exec(
        select(ClanMember).where(ClanMember.user_id == user.id).order_by(col(ClanMember.unido_en))
    ).first()
    if membresia is not None:
        fin = membresia.salido_en or utcnow()
        dias_en_clan = max(0, (fin - membresia.unido_en).days)

    return {
        # Sin los marcados a mano: la insignia se llama "hábitos demostrados" y una
        # casilla no demuestra nada (ADR-028).
        "evidencias": _contar(
            session,
            HabitLog,
            HabitLog.user_id == user.id,
            HabitLog.estado != LogStatus.RECHAZADO,
            HabitLog.tipo_evidencia != EvidenceType.CHECKBOX,
        ),
        # La máxima histórica y no la actual: la insignia recuerda lo que se consiguió.
        "racha_maxima": user.racha_maxima,
        "nivel": user.nivel,
        "dias_perfectos": _contar(
            session,
            DayClose,
            DayClose.user_id == user.id,
            col(DayClose.habitos_programados) > 0,
            col(DayClose.habitos_cumplidos) >= col(DayClose.habitos_programados),
        ),
        "retos_ganados": _contar(
            session,
            Challenge,
            Challenge.ganador_id == user.id,
            Challenge.estado == ChallengeStatus.TERMINADO,
        ),
        "votos_emitidos": _contar(session, PeerVote, PeerVote.votante_id == user.id),
        "temporadas_ganadas": _contar(
            session, SeasonEntry, SeasonEntry.user_id == user.id, SeasonEntry.posicion == 1
        ),
        "dias_en_clan": dias_en_clan,
    }


# --- Concesión ---


def desbloqueados(session: Session, user: User) -> list[UserAchievement]:
    return list(
        session.exec(
            select(UserAchievement)
            .where(UserAchievement.user_id == user.id)
            .order_by(col(UserAchievement.desbloqueado_en).desc())
        )
    )


def evaluar(session: Session, user: User) -> list[Logro]:
    """Concede lo que corresponda y devuelve lo nuevo. Seguro de llamar tantas veces como
    haga falta: lo ya concedido lo filtra el índice único."""
    ya = {a.slug for a in desbloqueados(session, user)}
    pendientes = [logro for logro in CATALOGO if logro.slug not in ya]
    if not pendientes:
        return []

    estado = metricas(session, user)
    nuevos: list[Logro] = []
    for logro in pendientes:
        if estado.get(logro.metrica, 0) >= logro.umbral and _conceder(session, user, logro):
            nuevos.append(logro)

    return nuevos


def _conceder(session: Session, user: User, logro: Logro) -> bool:
    try:
        session.add(UserAchievement(user_id=user.id, slug=logro.slug))
        session.commit()
    except IntegrityError:
        # Otra evaluación simultánea llegó antes. No es un error: es la restricción
        # haciendo su trabajo, igual que en las notificaciones deduplicadas.
        session.rollback()
        return False

    notifications.logro_desbloqueado(session, user, logro.nombre, logro.descripcion, logro.slug)
    capture(Event.ACHIEVEMENT_UNLOCKED, str(user.id), {"logro": logro.slug})
    logger.info("Logro desbloqueado", extra={"user_id": user.id, "logro": logro.slug})
    return True


def evaluar_silencioso(session: Session, user: User) -> None:
    """Evalúa sin dejar que un fallo tumbe la operación que lo provocó.

    Mismo criterio que las notificaciones y la analítica: registrar una evidencia no puede
    fallar porque el reparto de insignias tuviera un mal día. La siguiente evaluación
    concederá lo que esta se dejó, porque se concede por estado y no por evento.
    """
    try:
        evaluar(session, user)
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.exception("Fallo al evaluar logros", extra={"user_id": user.id})


def catalogo_con_estado(session: Session, user: User) -> list[tuple[Logro, bool, int]]:
    """Todo el catálogo con si está desbloqueado y cuánto lleva de la condición.

    El progreso se enseña también en los bloqueados a propósito: "45 de 100 días" es lo
    que convierte una lista de insignias grises en algo que se puede perseguir.
    """
    ya = {a.slug: a for a in desbloqueados(session, user)}
    estado = metricas(session, user)
    return [
        (logro, logro.slug in ya, min(estado.get(logro.metrica, 0), logro.umbral))
        for logro in CATALOGO
    ]


__all__ = [
    "POR_SLUG",
    "catalogo_con_estado",
    "desbloqueados",
    "evaluar",
    "evaluar_silencioso",
    "metricas",
]
