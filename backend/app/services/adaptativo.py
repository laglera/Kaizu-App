"""Dificultad adaptativa: mirar el histórico, proponer, y aplicar lo que se acepte.

La decisión de *qué* proponer vive en `core/adaptive.py`, que es puro. Aquí está lo que
necesita la base de datos: reunir el histórico de cada hábito, decidir si toca volver a
opinar, guardar la propuesta y aplicarla cuando el usuario dice que sí.

**Tres frenos** para que esto no se convierta en un sistema que da la lata:

1. **Una propuesta pendiente por hábito.** Si la anterior sigue sin contestar, no se
   acumula otra encima.
2. **Cooldown de tres semanas** desde la última propuesta, se aceptase o se descartase.
   Sin él, descartar una subida el lunes significaría verla otra vez el martes.
3. **Una pasada por semana y usuario**, garantizada por la clave de idempotencia del
   worker. Recorrer los hábitos de todo el mundo a diario no daría propuestas distintas:
   la ventana es de veintiún días.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select

from app.core import adaptive, game
from app.core.errors import ConflictError, NotFoundError
from app.core.time import local_today
from app.db.types import utcnow
from app.models.enums import EstadoSugerencia, LogStatus, SentidoAjuste
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.suggestion import HabitSuggestion
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)


# --- Consultas ---


def pendientes(session: Session, user: User) -> list[HabitSuggestion]:
    return list(
        session.exec(
            select(HabitSuggestion)
            .where(
                HabitSuggestion.user_id == user.id,
                HabitSuggestion.estado == EstadoSugerencia.PENDIENTE,
            )
            .order_by(col(HabitSuggestion.creada_en).desc())
        )
    )


def get_del_usuario(session: Session, user: User, sugerencia_id: int) -> HabitSuggestion:
    sugerencia = session.get(HabitSuggestion, sugerencia_id)
    if sugerencia is None or sugerencia.user_id != user.id:
        raise NotFoundError("Esa sugerencia no existe", code="sugerencia_no_encontrada")
    return sugerencia


# --- Generación ---


def generar_para(session: Session, user: User, hoy: date | None = None) -> list[HabitSuggestion]:
    """Revisa los hábitos activos de una persona y guarda las propuestas que salgan.

    Solo mira los activos y sin archivar: proponerle a alguien que suba el listón de un
    hábito que ya no practica es ruido, y el histórico de un hábito archivado no va a
    cambiar por mucho que se le opine.
    """
    hoy = hoy or local_today(user.timezone)
    desde = hoy - timedelta(days=game.ADAPTIVE_WINDOW_DAYS)
    hasta = hoy - timedelta(days=1)  # el día en curso aún no ha terminado

    habitos = session.exec(
        select(Habit).where(
            Habit.user_id == user.id,
            col(Habit.activo).is_(True),
            col(Habit.archivado_en).is_(None),
        )
    )

    nuevas: list[HabitSuggestion] = []
    for habit in habitos:
        if not _toca_opinar(session, habit):
            continue
        propuesta = adaptive.sugerir(_historico(session, habit, desde, hasta))
        if propuesta is None:
            continue
        nuevas.append(_guardar(session, user, habit, propuesta))

    return nuevas


def _historico(session: Session, habit: Habit, desde: date, hasta: date) -> adaptive.Historico:
    """Reúne lo que pasó con un hábito en la ventana.

    Los días programados se cuentan con `cuenta_el_dia()` —la misma función que usa el
    cierre de día— y no con un `WHERE` equivalente: dos definiciones de "este hábito
    tocaba" acabarían divergiendo, y la que decide el HP tiene que ser la misma que decide
    si el listón está bien puesto.
    """
    dias = [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]
    programados = sum(1 for dia in dias if habit.cuenta_el_dia(dia))

    logs = list(
        session.exec(
            select(HabitLog).where(
                HabitLog.habit_id == habit.id,
                col(HabitLog.fecha_local) >= desde,
                col(HabitLog.fecha_local) <= hasta,
                col(HabitLog.estado) != LogStatus.RECHAZADO,
            )
        )
    )
    valores = tuple(log.valor_metrica for log in logs if log.valor_metrica is not None)

    return adaptive.Historico(
        programados=programados,
        cumplidos=len(logs),
        dificultad=habit.dificultad,
        meta_metrica=habit.meta_metrica,
        valores=valores,
    )


def _toca_opinar(session: Session, habit: Habit) -> bool:
    """Si este hábito no tiene ya una propuesta pendiente ni una reciente."""
    ultima = session.exec(
        select(HabitSuggestion)
        .where(HabitSuggestion.habit_id == habit.id)
        .order_by(col(HabitSuggestion.creada_en).desc())
        .limit(1)
    ).first()
    if ultima is None:
        return True
    if ultima.estado is EstadoSugerencia.PENDIENTE:
        return False
    limite = ultima.creada_en + timedelta(days=game.ADAPTIVE_COOLDOWN_DAYS)
    return utcnow() >= limite


def _guardar(
    session: Session, user: User, habit: Habit, propuesta: adaptive.Ajuste
) -> HabitSuggestion:
    sugerencia = HabitSuggestion(
        user_id=user.id,
        habit_id=habit.id,
        sentido=propuesta.sentido,
        motivo=propuesta.motivo,
        dificultad_actual=habit.dificultad,
        dificultad_nueva=propuesta.dificultad_nueva,
        meta_actual=habit.meta_metrica,
        meta_nueva=propuesta.meta_nueva,
        ratio_porcentaje=propuesta.ratio_porcentaje,
        dias_observados=propuesta.dias_observados,
    )
    session.add(sugerencia)
    session.commit()
    session.refresh(sugerencia)

    notifications.ajuste_sugerido(
        session, user, habit.nombre, titulo(sugerencia, habit), texto(sugerencia, habit)
    )
    logger.info(
        "Ajuste sugerido",
        extra={"user_id": user.id, "habit_id": habit.id, "sentido": str(propuesta.sentido)},
    )
    return sugerencia


# --- Decisión del usuario ---


def aceptar(session: Session, user: User, sugerencia: HabitSuggestion) -> Habit:
    """Aplica la propuesta al hábito. Es el único camino por el que el sistema lo cambia.

    Se aplica **desde ya**, sin la espera de un día que sí tienen las altas y bajas de la
    lista activa: aquellas mueven cuántos hábitos cuentan ese día —y con ello el HP—,
    mientras que subir la meta de minutos no cambia el reparto del daño. Lo que sí cambia
    la dificultad es el XP de los siguientes registros, y esperar un día a eso solo
    conseguiría que el usuario no relacionase una cosa con la otra.
    """
    _exigir_pendiente(sugerencia)
    habit = session.get(Habit, sugerencia.habit_id)
    if habit is None or habit.user_id != user.id:
        raise NotFoundError("Ese hábito ya no existe", code="habito_no_encontrado")
    if habit.archivado:
        raise ConflictError(
            "Ese hábito está archivado: reactívalo antes de ajustarlo", code="habito_archivado"
        )

    if sugerencia.dificultad_nueva is not None:
        habit.dificultad = sugerencia.dificultad_nueva
    if sugerencia.meta_nueva is not None:
        habit.meta_metrica = sugerencia.meta_nueva

    sugerencia.estado = EstadoSugerencia.ACEPTADA
    sugerencia.resuelta_en = utcnow()
    session.add(habit)
    session.add(sugerencia)
    session.commit()
    session.refresh(habit)
    return habit


def descartar(session: Session, sugerencia: HabitSuggestion) -> HabitSuggestion:
    """Descartar no es un "no" definitivo: es un "ahora no".

    La fila se conserva descartada, y en tres semanas el sistema puede volver a mirar. Si
    la persona sigue cumpliendo el 100%, la propuesta vuelve; si no, no vuelve sola.
    """
    _exigir_pendiente(sugerencia)
    sugerencia.estado = EstadoSugerencia.DESCARTADA
    sugerencia.resuelta_en = utcnow()
    session.add(sugerencia)
    session.commit()
    session.refresh(sugerencia)
    return sugerencia


def _exigir_pendiente(sugerencia: HabitSuggestion) -> None:
    if sugerencia.estado is not EstadoSugerencia.PENDIENTE:
        raise ConflictError("Esa sugerencia ya está resuelta", code="sugerencia_resuelta")


# --- Redacción ---


def titulo(sugerencia: HabitSuggestion, habit: Habit) -> str:
    """El encabezado del aviso. Distinto según el sentido: "se te ha quedado corto" y
    "vamos a bajarlo" son dos noticias diferentes, y darlas con el mismo titular haría
    que la segunda se leyera como un reproche."""
    if sugerencia.sentido is SentidoAjuste.SUBIR:
        return f"«{habit.nombre}» se te ha quedado corto"
    return f"«{habit.nombre}» te está costando"


def texto(sugerencia: HabitSuggestion, habit: Habit) -> str:
    """La propuesta en una frase, con el porqué delante.

    Se redacta en el servidor y no en la interfaz porque la notificación tiene que llevar
    el mismo texto que la tarjeta: un aviso que dice una cosa y una pantalla que dice otra
    parecen dos propuestas distintas.
    """
    razon = (
        f"Has cumplido {sugerencia.ratio_porcentaje}% de los últimos "
        f"{sugerencia.dias_observados} días programados"
    )
    if sugerencia.meta_nueva is not None:
        unidad = habit.metrica_unidad or ""
        destino = f"{_cifra(sugerencia.meta_nueva)} {unidad}".strip()
        if sugerencia.meta_actual is None:
            return f"{razon}. ¿Te pones un objetivo de {destino}?"
        origen = f"{_cifra(sugerencia.meta_actual)} {unidad}".strip()
        verbo = "Subir" if sugerencia.sentido is SentidoAjuste.SUBIR else "Bajar"
        return f"{razon}. {verbo} el objetivo de {origen} a {destino}."

    verbo = "Subir" if sugerencia.sentido is SentidoAjuste.SUBIR else "Bajar"
    return (
        f"{razon}. {verbo} la dificultad de {sugerencia.dificultad_actual} "
        f"a {sugerencia.dificultad_nueva}."
    )


def _cifra(valor: Decimal) -> str:
    """Sin decimales cuando no los tiene: "35" y no "35,00"."""
    entero = valor.quantize(Decimal(1))
    return str(entero) if entero == valor else str(valor.normalize())
