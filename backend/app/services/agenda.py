"""La agenda por días: agendar, tachar y quitar tareas sueltas (ADR-045).

Las reglas son pocas y todas salen de lo mismo: una tarea agendada es un plan, no un
registro.

- **No se agenda en el pasado.** Apuntar el martes que el lunes se hizo algo es un diario,
  y para eso están los hábitos con su evidencia.
- **No se tacha lo que aún no ha llegado.** Tachar el viernes lo del domingo es tachar una
  intención.
- **Quitar se puede siempre**, también lo pasado: es la agenda de quien la escribe.

El «hoy» es el día de juego (ADR-043): a la 01:30 sigue siendo ayer, igual que en el resto
del panel. Sin eso, una tarea de anoche no se podría tachar de madrugada.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlmodel import Session, col, func, select

from app.core.errors import BadRequestError, NotFoundError
from app.core.time import local_today
from app.db.types import utcnow
from app.models.agenda import TareaAgendada
from app.models.user import User

# Una agenda, no un gestor de proyectos: si un día necesita más, el problema no es el tope.
MAX_POR_DIA = 20
# Hasta dónde se puede agendar. Un año da para «la revisión de enero» sin abrir la puerta a
# fechas absurdas por un error al teclear el año.
DIAS_ADELANTE = 366
# El tramo más largo que se sirve de una vez: el calendario pide un año atrás y un
# trimestre adelante, y esto deja margen sin permitir pedir la historia entera de golpe.
TRAMO_MAX_DIAS = 600


def listar(session: Session, user: User, desde: date, hasta: date) -> list[TareaAgendada]:
    if hasta < desde:
        raise BadRequestError(
            "El final del tramo va antes que el principio", code="tramo_invertido"
        )
    if (hasta - desde).days > TRAMO_MAX_DIAS:
        raise BadRequestError(
            f"Como mucho {TRAMO_MAX_DIAS} días de una vez", code="tramo_demasiado_largo"
        )
    return list(
        session.exec(
            select(TareaAgendada)
            .where(
                TareaAgendada.user_id == user.id,
                col(TareaAgendada.fecha) >= desde,
                col(TareaAgendada.fecha) <= hasta,
            )
            .order_by(col(TareaAgendada.fecha), col(TareaAgendada.creada_en))
        )
    )


def agendar(session: Session, user: User, fecha: date, texto: str) -> TareaAgendada:
    limpio = texto.strip()
    if not limpio:
        raise BadRequestError("Escribe la tarea antes de agendarla", code="tarea_vacia")

    hoy = local_today(user.timezone)
    if fecha < hoy:
        raise BadRequestError("No se puede agendar en un día que ya ha pasado", code="dia_pasado")
    if fecha > hoy + timedelta(days=DIAS_ADELANTE):
        raise BadRequestError("Solo se puede agendar hasta dentro de un año", code="dia_lejano")

    del_dia = session.exec(
        select(func.count())
        .select_from(TareaAgendada)
        .where(TareaAgendada.user_id == user.id, TareaAgendada.fecha == fecha)
    ).one()
    if int(del_dia) >= MAX_POR_DIA:
        raise BadRequestError(
            f"Ese día ya tiene {MAX_POR_DIA} tareas agendadas", code="dia_completo"
        )

    tarea = TareaAgendada(user_id=user.id, fecha=fecha, texto=limpio)
    session.add(tarea)
    session.commit()
    session.refresh(tarea)
    return tarea


def marcar(session: Session, user: User, tarea_id: int, hecha: bool) -> TareaAgendada:
    tarea = _propia(session, user, tarea_id)
    if hecha and tarea.fecha > local_today(user.timezone):
        raise BadRequestError("Ese día aún no ha llegado", code="dia_futuro")
    if hecha != tarea.hecha:
        tarea.hecha_en = utcnow() if hecha else None
        session.add(tarea)
        session.commit()
        session.refresh(tarea)
    return tarea


def quitar(session: Session, user: User, tarea_id: int) -> None:
    tarea = _propia(session, user, tarea_id)
    session.delete(tarea)
    session.commit()


def _propia(session: Session, user: User, tarea_id: int) -> TareaAgendada:
    tarea = session.get(TareaAgendada, tarea_id)
    # El mismo 404 para «no existe» y «es de otra persona»: distinguirlos permitiría
    # recorrer ids para saber cuántas tareas tiene la gente.
    if tarea is None or tarea.user_id != user.id:
        raise NotFoundError("Esa tarea no existe", code="tarea_no_encontrada")
    return tarea
