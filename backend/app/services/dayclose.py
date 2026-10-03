"""Cierre de día: anota cómo quedó cada día (DECISIONS.md §3).

Hasta ADR-046 el cierre aplicaba vida, racha, bonus de XP y el bloqueo a 0 de vida. Ahora
solo anota cuántos hábitos tocaban y cuántos se cumplieron, que es lo que pintan el resumen
anual y el calendario. Conserva las protecciones de entonces porque siguen teniendo
sentido:

- **Doble idempotencia.** La clave `(job_name, run_key)` de `scheduler_run` y el índice
  único `(user_id, fecha_local)` de `day_close`: un fallo a mitad no anota el día dos veces.
- **Un día se cierra una vez y no se reabre.** Ni al rechazar una evidencia después
  (`services/moderation.py`), ni al editar un hábito: el historial dice cómo fue el día con
  la lista que tenía entonces.
- **La ventana de recuperación está acotada.** Los días fuera de ella no se cierran, y el
  historial los presenta como lo que son: días sin datos.

**Por qué el cierre vive aquí y no en el worker**: para poder probarlo llamando a una
función con una fecha, sin scheduler y sin reloj. Es la lógica que más caro sale
equivocar, y la que menos margen deja para descubrirlo en producción.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlmodel import Session, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game
from app.core.time import local_game_date, local_today
from app.models.day_close import DayClose
from app.models.user import User
from app.services import logs as logs_service
from app.services import notifications

logger = logging.getLogger(__name__)

JOB_CIERRE = "close_day"


# --- Qué días quedan por cerrar ---


def dias_pendientes(user: User, hasta: date) -> list[date]:
    """Días locales sin cerrar hasta `hasta` (inclusive), recortados a la ventana.

    El primer día posible es el del registro: antes no había cuenta, ni hábitos que anotar.
    """
    if user.fecha_ultimo_cierre is not None:
        primer_dia = user.fecha_ultimo_cierre + timedelta(days=1)
    else:
        # `creado_en` es UTC; el día que cuenta es el local de esa persona.
        primer_dia = local_game_date(user.creado_en, user.timezone)
    if primer_dia > hasta:
        return []

    total = (hasta - primer_dia).days + 1
    if total > game.MAX_DAY_CLOSE_BACKLOG_DAYS:
        primer_dia = hasta - timedelta(days=game.MAX_DAY_CLOSE_BACKLOG_DAYS - 1)
        logger.info(
            "Backlog recortado",
            extra={"user_id": user.id, "dias_omitidos": total - game.MAX_DAY_CLOSE_BACKLOG_DAYS},
        )
    return [primer_dia + timedelta(days=n) for n in range((hasta - primer_dia).days + 1)]


def dia_a_cerrar(timezone: str, ahora=None) -> date:
    """El día que acaba de terminar cuando se cruza la hora de corte.

    A las 04:00 locales del día D lo que se cierra es D−1. El corte no está a medianoche a
    propósito: quien registra su lectura a la 01:30 lo vive como "anoche" (DECISIONS.md §3).
    """
    return local_today(timezone, ahora) - timedelta(days=1)


def ya_cerrado(session: Session, user: User, dia: date) -> DayClose | None:
    return session.exec(
        select(DayClose).where(DayClose.user_id == user.id, DayClose.fecha_local == dia)
    ).first()


# --- El cierre ---


def cerrar_dia(session: Session, user: User, dia: date) -> DayClose | None:
    """Cierra un día local. Devuelve `None` si ya estaba cerrado.

    Cerrar es anotar: cuántos hábitos tocaban y cuántos se cumplieron, con la lista de
    entonces. No mueve nada más (ADR-046).
    """
    existente = ya_cerrado(session, user, dia)
    if existente is not None:
        return None

    programados_habitos = logs_service.habitos_del_dia(session, user, dia)
    logs = logs_service.logs_del_dia(session, user, dia)
    programados = len(programados_habitos)
    cumplidos = sum(
        1 for h in programados_habitos if (log := logs.get(h.id)) and log.cuenta_como_cumplido
    )

    cierre = DayClose(
        user_id=user.id,
        fecha_local=dia,
        habitos_programados=programados,
        habitos_cumplidos=cumplidos,
    )
    user.fecha_ultimo_cierre = dia
    session.add(cierre)
    session.add(user)
    session.commit()
    session.refresh(cierre)
    session.refresh(user)

    _avisar(session, user, cierre)
    return cierre


def _avisar(session: Session, user: User, cierre: DayClose) -> None:
    """Aviso y analítica del cierre. Nada de esto puede alterar lo ya guardado."""
    capture(
        Event.DAY_CLOSED,
        str(user.id),
        {
            "fecha": cierre.fecha_local.isoformat(),
            "programados": cierre.habitos_programados,
            "cumplidos": cierre.habitos_cumplidos,
        },
    )
    if cierre.habitos_programados > 0:
        notifications.dia_cerrado(
            session,
            user,
            cierre.fecha_local,
            cierre.habitos_cumplidos,
            cierre.habitos_programados,
        )


# --- Recuperación de días atrasados ---


def procesar_usuario(session: Session, user: User, hasta: date) -> list[DayClose]:
    """Cierra todos los días pendientes de un usuario hasta `hasta`, en orden.

    En orden, para que `fecha_ultimo_cierre` avance día a día y una caída a mitad deje
    pendientes justo los que faltan.
    """
    cerrados: list[DayClose] = []
    for dia in dias_pendientes(user, hasta):
        cierre = cerrar_dia(session, user, dia)
        if cierre is not None:
            cerrados.append(cierre)
    return cerrados
