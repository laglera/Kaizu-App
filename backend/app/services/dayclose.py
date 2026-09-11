"""Cierre de día: aplica HP, racha, bonus y bloqueo (DECISIONS.md §2 y §3).

Es la única función del sistema que quita cosas al usuario, y por eso es la que más
protecciones lleva:

- **Doble idempotencia.** La clave `(job_name, run_key)` de `scheduler_run` y el índice
  único `(user_id, fecha_local)` de `day_close`. Con una sola bastaría en teoría; con dos,
  un fallo a mitad de la transacción tampoco produce daño doble al reintentarse.
- **Un día se cierra una vez y no se reabre.** Ni al rechazar una evidencia después
  (`services/moderation.py`), ni al editar un hábito. Reabrir significaría recalcular en
  cascada todos los días posteriores, porque la racha y el nivel dependen de la secuencia.
- **La ventana de recuperación está acotada.** Quien lleva dos meses sin aparecer está
  bloqueado desde el quinto día: seguir restando HP no cambia su estado y sí obliga al
  worker a recorrer sesenta días por usuario. Los días fuera de la ventana no se cierran,
  y la boleta los presenta como lo que son: días sin datos.

**Por qué el cierre vive aquí y no en el worker**: para poder probarlo llamando a una
función con una fecha, sin scheduler y sin reloj. Es la lógica que más caro sale
equivocar, y la que menos margen deja para descubrirlo en producción.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game, scoring
from app.core.time import local_game_date, local_today
from app.db.types import utcnow
from app.models.day_close import DayClose
from app.models.enums import AccountStatus
from app.models.rest import RestPeriod
from app.models.user import User
from app.services import logs as logs_service
from app.services import notifications

logger = logging.getLogger(__name__)

JOB_CIERRE = "close_day"


# --- Qué días quedan por cerrar ---


def dias_pendientes(user: User, hasta: date) -> list[date]:
    """Días locales sin cerrar hasta `hasta` (inclusive), recortados a la ventana.

    El primer día posible es el del registro: cerrar días anteriores a la existencia de la
    cuenta produciría daño por hábitos que nadie tenía.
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
    propósito: quien registra su lectura a la 01:30 lo vive como "anoche", y penalizarlo
    es la clase de injusticia que produce reseñas de una estrella (DECISIONS.md §3).
    """
    return local_today(timezone, ahora) - timedelta(days=1)


def en_descanso(session: Session, user: User, dia: date) -> bool:
    periodos = session.exec(
        select(RestPeriod).where(
            RestPeriod.user_id == user.id,
            col(RestPeriod.cancelado_en).is_(None),
            col(RestPeriod.desde) <= dia,
            col(RestPeriod.hasta) >= dia,
        )
    )
    return any(p.cubre(dia) for p in periodos)


def ya_cerrado(session: Session, user: User, dia: date) -> DayClose | None:
    return session.exec(
        select(DayClose).where(DayClose.user_id == user.id, DayClose.fecha_local == dia)
    ).first()


# --- El cierre ---


def cerrar_dia(session: Session, user: User, dia: date) -> DayClose | None:
    """Cierra un día local. Devuelve `None` si ya estaba cerrado.

    Todo lo que cambia —HP, racha, nivel, monedas, estado de la cuenta— se escribe en el
    mismo commit que la fila de `DayClose`. Si algo falla, no queda un usuario con el HP
    restado y sin constancia de por qué.
    """
    existente = ya_cerrado(session, user, dia)
    if existente is not None:
        return None

    hp_antes = user.hp_actual
    racha_antes = user.racha_actual
    descanso = en_descanso(session, user, dia)

    if descanso:
        # HP y racha congelados: el día se registra para que el backlog no lo reprocese,
        # pero no mueve nada (DECISIONS.md §2.6).
        cierre = DayClose(
            user_id=user.id,
            fecha_local=dia,
            habitos_programados=0,
            habitos_cumplidos=0,
            hp_antes=hp_antes,
            hp_despues=hp_antes,
            delta_hp=Decimal(0),
            racha_antes=racha_antes,
            racha_resultante=racha_antes,
            en_descanso=True,
        )
        return _guardar(session, user, cierre, dia)

    programados_habitos = logs_service.habitos_del_dia(session, user, dia)
    logs = logs_service.logs_del_dia(session, user, dia)
    programados = len(programados_habitos)
    cumplidos = sum(
        1 for h in programados_habitos if (log := logs.get(h.id)) and log.cuenta_como_cumplido
    )

    delta = scoring.delta_hp(programados, cumplidos)
    perfecto = programados > 0 and cumplidos >= programados
    bloqueado = user.estado_cuenta is AccountStatus.BLOQUEADA

    if bloqueado:
        # Estando bloqueado el HP no se mueve por días parciales: la única salida es un
        # día completo, y devuelve 30, no el máximo. El bloqueo tiene que costar algo,
        # pero la salida tiene que estar a 24 h de distancia (DECISIONS.md §2.1).
        hp_despues = Decimal(game.HP_ON_UNBLOCK) if perfecto else user.hp_actual
    else:
        hp_despues = scoring.aplicar_hp(user.hp_actual, delta, user.hp_max)

    racha, escudos, escudo_usado = scoring.resultado_racha(
        user.racha_actual, programados, cumplidos, user.escudos_racha
    )

    xp_bonus = game.XP_PERFECT_DAY_BONUS if perfecto else 0
    coins = game.COINS_PERFECT_DAY if perfecto else 0

    cierre = DayClose(
        user_id=user.id,
        fecha_local=dia,
        habitos_programados=programados,
        habitos_cumplidos=cumplidos,
        hp_antes=hp_antes,
        hp_despues=hp_despues,
        delta_hp=delta,
        racha_antes=racha_antes,
        racha_resultante=racha,
        escudo_usado=escudo_usado,
        xp_bonus=xp_bonus,
        coins_otorgadas=coins,
    )

    nivel_previo = user.nivel
    user.hp_actual = hp_despues
    user.racha_actual = racha
    user.racha_maxima = max(user.racha_maxima, racha)
    user.escudos_racha = escudos
    user.coins += coins
    if xp_bonus:
        user.xp_total += xp_bonus
        user.nivel = scoring.nivel_para_xp(user.xp_total)
        if user.nivel > nivel_previo:
            user.coins += game.COINS_LEVEL_UP * (user.nivel - nivel_previo)

    desbloqueado = bloqueado and perfecto
    if desbloqueado:
        user.estado_cuenta = AccountStatus.ACTIVA
        user.bloqueada_desde = None
    bloqueo_nuevo = not bloqueado and hp_despues <= 0
    if bloqueo_nuevo:
        user.estado_cuenta = AccountStatus.BLOQUEADA
        user.bloqueada_desde = utcnow()

    cierre = _guardar(session, user, cierre, dia)
    _avisar(
        session,
        user,
        cierre,
        racha_antes=racha_antes,
        escudo_usado=escudo_usado,
        bloqueo_nuevo=bloqueo_nuevo,
        desbloqueado=desbloqueado,
        nivel_previo=nivel_previo,
    )
    # El cierre mueve racha, nivel y días perfectos: las tres métricas de las que dependen
    # la mitad de las insignias. Silencioso porque el daño de HP ya está aplicado y un
    # fallo aquí no puede provocar que el cierre se reintente.
    from app.services import logros as logros_service

    logros_service.evaluar_silencioso(session, user)
    return cierre


def _guardar(session: Session, user: User, cierre: DayClose, dia: date) -> DayClose:
    user.fecha_ultimo_cierre = dia
    session.add(cierre)
    session.add(user)
    session.commit()
    session.refresh(cierre)
    session.refresh(user)
    return cierre


def _avisar(
    session: Session,
    user: User,
    cierre: DayClose,
    *,
    racha_antes: int,
    escudo_usado: bool,
    bloqueo_nuevo: bool,
    desbloqueado: bool,
    nivel_previo: int,
) -> None:
    """Avisos y analítica del cierre. Nada de esto puede alterar lo ya guardado."""
    capture(
        Event.DAY_CLOSED,
        str(user.id),
        {
            "fecha": cierre.fecha_local.isoformat(),
            "programados": cierre.habitos_programados,
            "cumplidos": cierre.habitos_cumplidos,
            "delta_hp": float(cierre.delta_hp),
            "racha": cierre.racha_resultante,
            "en_descanso": cierre.en_descanso,
        },
    )
    if cierre.en_descanso:
        return

    if cierre.habitos_programados > 0:
        notifications.dia_cerrado(
            session,
            user,
            cierre.fecha_local,
            cierre.habitos_cumplidos,
            cierre.habitos_programados,
            # Lo que se movió de verdad, no el delta teórico: con la vida al máximo un día
            # perfecto no «recupera 10», y a 0 ya no se pierde nada más.
            cierre.hp_despues - cierre.hp_antes,
        )
    if user.nivel > nivel_previo:
        notifications.nivel_subido(session, user, user.nivel, scoring.liga_de_nivel(user.nivel))
    if escudo_usado:
        notifications.escudo_usado(session, user, user.escudos_racha, cierre.fecha_local)
    if racha_antes > 0 and cierre.racha_resultante == 0:
        capture(Event.STREAK_BROKEN, str(user.id), {"racha": racha_antes})
        notifications.racha_rota(session, user, racha_antes, cierre.fecha_local)
    if bloqueo_nuevo:
        capture(Event.HP_ZERO, str(user.id), {"fecha": cierre.fecha_local.isoformat()})
        notifications.cuenta_bloqueada(session, user, cierre.fecha_local)
    elif desbloqueado:
        notifications.cuenta_desbloqueada(session, user, cierre.fecha_local)
    elif 0 < user.hp_actual <= game.HP_LOW_THRESHOLD:
        notifications.hp_bajo(session, user, user.hp_actual, cierre.fecha_local)


# --- Recuperación de días atrasados ---


def procesar_usuario(session: Session, user: User, hasta: date) -> list[DayClose]:
    """Cierra todos los días pendientes de un usuario hasta `hasta`, en orden.

    El orden es imprescindible y no una preferencia: la racha del día 3 depende del
    resultado del día 2. Procesarlos en otro orden daría una racha distinta.
    """
    cerrados: list[DayClose] = []
    for dia in dias_pendientes(user, hasta):
        cierre = cerrar_dia(session, user, dia)
        if cierre is not None:
            cerrados.append(cierre)
    return cerrados
