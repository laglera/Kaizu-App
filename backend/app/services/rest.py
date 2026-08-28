"""Modo descanso: pedir, consultar y cancelar días congelados (DECISIONS.md §2.6).

La regla que da sentido a toda la función es la antelación de 24 h. Sin ella, el modo
descanso se pide a las 23:50 del día que ya se ha perdido y el castigo por fallar deja de
existir. Con ella, es planificación: el viaje, el examen, la operación que ya se sabe.

Siete días naturales al año, contados sobre los últimos 365 días y no sobre el año
natural: si fuera por año natural, quien empieza en noviembre tendría catorce días en su
primer trimestre y siete en todo el año siguiente.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

from sqlmodel import Session, col, select

from app.core import game
from app.core.errors import ConflictError, NotFoundError
from app.core.time import local_today
from app.db.types import utcnow
from app.models.rest import RestPeriod
from app.models.user import User

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SaldoDescanso:
    disponibles: int
    usados: int
    total_anual: int
    primer_dia_solicitable: date
    periodos: list[RestPeriod]


def _vigentes(session: Session, user: User) -> list[RestPeriod]:
    return list(
        session.exec(
            select(RestPeriod)
            .where(RestPeriod.user_id == user.id, col(RestPeriod.cancelado_en).is_(None))
            .order_by(col(RestPeriod.desde).desc())
        )
    )


def saldo(session: Session, user: User) -> SaldoDescanso:
    hoy = local_today(user.timezone)
    hace_un_ano = hoy - timedelta(days=365)
    periodos = _vigentes(session, user)
    # Solo cuentan los días dentro de la ventana móvil: un descanso de hace catorce meses
    # ya no consume saldo.
    usados = sum(p.dias for p in periodos if p.hasta >= hace_un_ano)
    return SaldoDescanso(
        disponibles=max(0, game.REST_DAYS_PER_YEAR - usados),
        usados=usados,
        total_anual=game.REST_DAYS_PER_YEAR,
        primer_dia_solicitable=hoy + timedelta(days=1),
        periodos=periodos,
    )


def solicitar(session: Session, user: User, desde: date, hasta: date) -> RestPeriod:
    hoy = local_today(user.timezone)
    dias = (hasta - desde).days + 1

    if hasta < desde:
        raise ConflictError("La fecha de fin es anterior a la de inicio", code="rango_invalido")
    if desde <= hoy:
        raise ConflictError(
            f"El descanso se pide con {game.REST_MODE_NOTICE_HOURS} h de antelación: "
            f"el primer día que puedes elegir es el {(hoy + timedelta(days=1)).isoformat()}.",
            code="sin_antelacion",
        )

    actual = saldo(session, user)
    if dias > actual.disponibles:
        raise ConflictError(
            f"Pides {dias} días y te quedan {actual.disponibles} de los "
            f"{game.REST_DAYS_PER_YEAR} anuales.",
            code="sin_saldo_descanso",
        )

    solapado = any(p.desde <= hasta and p.hasta >= desde for p in _vigentes(session, user))
    if solapado:
        raise ConflictError("Ya tienes un descanso que cubre esas fechas", code="descanso_solapado")

    periodo = RestPeriod(user_id=user.id, desde=desde, hasta=hasta)
    session.add(periodo)
    session.commit()
    session.refresh(periodo)
    logger.info(
        "Descanso solicitado", extra={"user_id": user.id, "desde": str(desde), "dias": dias}
    )
    return periodo


def cancelar(session: Session, user: User, periodo_id: int) -> RestPeriod:
    """Cancelar devuelve los días al saldo, pero solo si aún no han empezado.

    Cancelar un descanso en curso permitiría usarlo como red: activarlo el lunes, ver si
    la semana va bien y cancelarlo el miércoles para recuperar los días. Los días ya
    congelados están gastados.
    """
    periodo = session.get(RestPeriod, periodo_id)
    if periodo is None or periodo.user_id != user.id:
        raise NotFoundError("Ese descanso no existe", code="descanso_no_encontrado")
    if periodo.cancelado:
        return periodo
    if periodo.desde <= local_today(user.timezone):
        raise ConflictError(
            "Este descanso ya ha empezado y no se puede cancelar", code="descanso_en_curso"
        )
    periodo.cancelado_en = utcnow()
    session.add(periodo)
    session.commit()
    session.refresh(periodo)
    return periodo
