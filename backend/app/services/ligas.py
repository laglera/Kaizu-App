"""Ligas por temporada: clasificación semanal y ascensos (Fase 3, tarea 3).

La competición que no reparte nada. Subir de división da estatus y ninguna ventaja de
juego: en cuanto la clasificación premiara con coins o con HP, hacer trampa dejaría de ser
una cuestión de amor propio y el jurado de la tarea 2 se convertiría en un tribunal.

**El XP de la temporada se calcula, no se acumula.** Sale de sumar lo que ya está en
`habit_log.xp_otorgado` y `day_close.xp_bonus` dentro de las fechas de la temporada. Un
contador incremental habría que tocarlo desde los cinco sitios que hoy suman o restan XP
—incluidos los dos que lo revocan al retirar evidencia—, y el primero que se olvidara
dejaría una clasificación premiando trampas ya retiradas. Al cerrar sí se congela el
resultado: eso es histórico y no puede volver a moverse.

**La semana es la misma para todos, en UTC.** A diferencia del día de juego, que sí es
local a cada usuario, dos personas de la misma división tienen que competir en la misma
ventana o la clasificación no compara nada.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlmodel import Session, col, func, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game
from app.db.types import utcnow
from app.models.day_close import DayClose
from app.models.enums import Division, MovimientoDivision
from app.models.habit_log import HabitLog
from app.models.season import Season, SeasonEntry
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)

# De menor a mayor: el orden es el que decide qué significa subir y bajar.
ESCALERA: tuple[Division, ...] = (
    Division.BRONCE,
    Division.PLATA,
    Division.ORO,
    Division.PLATINO,
    Division.DIAMANTE,
)


# --- Temporada ---


def semana_de(dia: date) -> tuple[date, date]:
    """El lunes y el domingo de la semana que contiene ese día."""
    inicio = dia - timedelta(days=dia.weekday())
    return inicio, inicio + timedelta(days=game.SEASON_DAYS - 1)


def temporada_actual(session: Session, hoy: date | None = None) -> Season:
    """La temporada en curso, creándola si es la primera vez que alguien pregunta.

    Se crea bajo demanda y no con una migración de datos: una temporada es una fila
    derivada del calendario, y sembrarla en la migración obligaría a inventar el número de
    la primera semana en la que nadie jugó todavía.
    """
    hoy = hoy or utcnow().date()
    inicio, fin = semana_de(hoy)

    existente = session.exec(select(Season).where(Season.inicio == inicio)).first()
    if existente is not None:
        return existente

    ultima = session.exec(select(Season).order_by(col(Season.numero).desc())).first()
    temporada = Season(numero=(ultima.numero + 1) if ultima else 1, inicio=inicio, fin=fin)
    session.add(temporada)
    session.commit()
    session.refresh(temporada)
    return temporada


def inscripcion(session: Session, user: User, temporada: Season) -> SeasonEntry:
    """La entrada de esta persona en la temporada. La crea si aún no compite.

    Todo el mundo empieza en bronce y sube desde ahí: sembrar la división inicial a partir
    del nivel mezclaría las dos escalas —cuánto has jugado y cómo te fue esta semana— que
    el producto quiere mantener separadas.
    """
    entrada = session.exec(
        select(SeasonEntry).where(
            SeasonEntry.season_id == temporada.id, SeasonEntry.user_id == user.id
        )
    ).first()
    if entrada is not None:
        return entrada

    entrada = SeasonEntry(
        season_id=temporada.id,
        user_id=user.id,
        division=_division_heredada(session, user, temporada),
    )
    session.add(entrada)
    session.commit()
    session.refresh(entrada)
    return entrada


def _division_heredada(session: Session, user: User, temporada: Season) -> Division:
    """En qué división entra: la que dejó la última vez que compitió, o bronce."""
    anterior = session.exec(
        select(SeasonEntry)
        .join(Season, col(SeasonEntry.season_id) == col(Season.id))
        .where(SeasonEntry.user_id == user.id, col(Season.numero) < temporada.numero)
        .order_by(col(Season.numero).desc())
    ).first()
    if anterior is None:
        return Division.BRONCE
    return mover(anterior.division, anterior.movimiento)


# --- XP de la temporada ---


def xp_en(session: Session, user: User, temporada: Season) -> int:
    """XP que esta persona ha sumado dentro de la temporada.

    Los dos sumandos son los dos sitios donde el juego otorga XP: cada evidencia
    registrada y el bonus de día perfecto que escribe el cierre de día.
    """
    de_habitos = session.exec(
        select(func.coalesce(func.sum(HabitLog.xp_otorgado), 0)).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= temporada.inicio,
            col(HabitLog.fecha_local) <= temporada.fin,
        )
    ).one()
    de_bonus = session.exec(
        select(func.coalesce(func.sum(DayClose.xp_bonus), 0)).where(
            DayClose.user_id == user.id,
            col(DayClose.fecha_local) >= temporada.inicio,
            col(DayClose.fecha_local) <= temporada.fin,
        )
    ).one()
    return int(de_habitos) + int(de_bonus)


def clasificacion(
    session: Session, temporada: Season, division: Division
) -> list[tuple[User, int]]:
    """La tabla de una división, de más a menos XP.

    Con la temporada cerrada se lee el XP congelado; con la temporada abierta se calcula al
    vuelo, que es lo que permite que la clasificación se mueva mientras la gente juega.
    """
    entradas = session.exec(
        select(SeasonEntry).where(
            SeasonEntry.season_id == temporada.id, SeasonEntry.division == division
        )
    ).all()
    if not entradas:
        return []

    usuarios = {
        u.id: u
        for u in session.exec(
            select(User).where(col(User.id).in_([e.user_id for e in entradas]))
        ).all()
    }

    filas = [
        (
            usuarios[e.user_id],
            xp_en(session, usuarios[e.user_id], temporada) if temporada.abierta else e.xp_final,
        )
        for e in entradas
        if e.user_id in usuarios
    ]
    # A igualdad de XP, primero quien lleva más racha: hace falta un desempate estable, y
    # el orden alfabético premiaría el nombre de usuario.
    return sorted(filas, key=lambda f: (-f[1], -f[0].racha_actual, f[0].id))


# --- Cierre ---


def cerrar_temporada(session: Session, temporada: Season) -> int:
    """Congela el resultado, decide ascensos y descensos y avisa. Devuelve cuántos movió.

    Idempotente por `cerrada_en`: el worker puede reintentar sin repartir dos veces los
    ascensos ni mandar el aviso dos veces.
    """
    if not temporada.abierta:
        return 0

    movidos = 0
    for division in ESCALERA:
        filas = clasificacion(session, temporada, division)
        if not filas:
            continue

        suben, bajan = cupos(len(filas))
        for posicion, (usuario, xp) in enumerate(filas, start=1):
            entrada = session.exec(
                select(SeasonEntry).where(
                    SeasonEntry.season_id == temporada.id, SeasonEntry.user_id == usuario.id
                )
            ).first()
            if entrada is None:
                continue

            entrada.xp_final = xp
            entrada.posicion = posicion
            entrada.movimiento = _movimiento(division, posicion, len(filas), suben, bajan, xp)
            session.add(entrada)
            if entrada.movimiento is not MovimientoDivision.SIGUE:
                movidos += 1

    temporada.cerrada_en = utcnow()
    session.add(temporada)
    session.commit()

    _avisar(session, temporada)
    _repartir_insignias(session, temporada)
    capture(Event.SEASON_CLOSED, "sistema", {"temporada": temporada.numero, "movidos": movidos})
    logger.info("Temporada cerrada", extra={"temporada": temporada.numero, "movidos": movidos})
    return movidos


def cupos(participantes: int) -> tuple[int, int]:
    """Cuántos suben y cuántos bajan en una división de ese tamaño.

    Con menos de tres personas no se mueve nadie: en un grupo de dos, el 30% redondeado
    hacia arriba asciende al primero y desciende al segundo, y la división entera se
    vacía cada semana por aritmética y no por mérito.
    """
    if participantes < 3:
        return 0, 0
    suben = max(1, int(participantes * game.SEASON_PROMOTED_RATIO))
    bajan = max(1, int(participantes * game.SEASON_RELEGATED_RATIO))
    return suben, bajan


def _movimiento(
    division: Division, posicion: int, total: int, suben: int, bajan: int, xp: int
) -> MovimientoDivision:
    es_la_mas_alta = division is ESCALERA[-1]
    es_la_mas_baja = division is ESCALERA[0]

    if posicion <= suben and not es_la_mas_alta and xp >= game.SEASON_MIN_XP_TO_PROMOTE:
        return MovimientoDivision.SUBE
    if posicion > total - bajan and not es_la_mas_baja:
        return MovimientoDivision.BAJA
    return MovimientoDivision.SIGUE


def mover(division: Division, movimiento: MovimientoDivision | None) -> Division:
    indice = ESCALERA.index(division)
    if movimiento is MovimientoDivision.SUBE:
        return ESCALERA[min(indice + 1, len(ESCALERA) - 1)]
    if movimiento is MovimientoDivision.BAJA:
        return ESCALERA[max(indice - 1, 0)]
    return division


def _avisar(session: Session, temporada: Season) -> None:
    entradas = session.exec(select(SeasonEntry).where(SeasonEntry.season_id == temporada.id)).all()
    for entrada in entradas:
        usuario = session.get(User, entrada.user_id)
        if usuario is None:
            continue
        notifications.temporada_cerrada(
            session,
            usuario,
            temporada.numero,
            entrada.division,
            entrada.movimiento or MovimientoDivision.SIGUE,
            entrada.posicion or 0,
        )


def _repartir_insignias(session: Session, temporada: Season) -> None:
    """La insignia de acabar primero solo puede concederse cuando la posición existe, y la
    posición no existe hasta que la temporada se cierra."""
    from app.services import logros as logros_service

    for entrada in session.exec(
        select(SeasonEntry).where(SeasonEntry.season_id == temporada.id)
    ).all():
        usuario = session.get(User, entrada.user_id)
        if usuario is not None:
            logros_service.evaluar_silencioso(session, usuario)


def cerrar_vencidas(session: Session, hoy: date | None = None) -> int:
    """Cierra las temporadas cuya última fecha ya pasó. La ejecuta el worker."""
    hoy = hoy or utcnow().date()
    vencidas = session.exec(
        select(Season).where(col(Season.cerrada_en).is_(None), col(Season.fin) < hoy)
    ).all()
    return sum(cerrar_temporada(session, t) for t in vencidas)
