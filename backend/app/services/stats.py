"""La boleta: qué ha pasado en los últimos 30 días.

Sale de `day_close` y no de recalcular sobre el histórico de logs. La diferencia no es de
rendimiento sino de veracidad: el cierre guardó lo que pasó *con la configuración de
entonces*, y recalcular hoy usaría los hábitos y las dificultades de ahora. Un usuario que
cambió un hábito la semana pasada vería reescrita su propia historia.

Los días sin fila de `day_close` —los anteriores al registro, o los que quedaron fuera de
la ventana de recuperación— se cuentan como días sin datos y no como días fallados. Una
boleta que castiga por el tiempo en que el sistema no estaba mirando no dice la verdad.

**Las métricas por hábito** (minutos de ejercicio, páginas leídas) sí salen de los logs:
son el único sitio donde está `valor_metrica`, y son la parte de la boleta que el usuario
puede contar y verificar por su cuenta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select

from app.core import scoring
from app.core.time import local_today
from app.models.day_close import DayClose
from app.models.enums import LogStatus
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.user import User

VENTANA_DIAS = 30


@dataclass(slots=True)
class MetricaHabito:
    habit_id: int
    nombre: str
    dificultad: str
    programados: int
    cumplidos: int
    metrica_nombre: str | None
    metrica_unidad: str | None
    metrica_total: Decimal | None
    metrica_media: Decimal | None

    @property
    def porcentaje(self) -> int:
        return round(100 * self.cumplidos / self.programados) if self.programados else 0


@dataclass(slots=True)
class PuntoDiario:
    fecha: date
    programados: int
    cumplidos: int
    hp: Decimal
    racha: int
    en_descanso: bool


@dataclass(slots=True)
class Boleta:
    desde: date
    hasta: date
    dias_con_datos: int
    dias_perfectos: int
    dias_cumplidos: int
    habitos_programados: int
    habitos_cumplidos: int
    xp_ganado: int
    nivel: int
    liga: str
    racha_actual: int
    racha_maxima: int
    hp_actual: Decimal
    hp_max: int
    evidencias: int
    serie: list[PuntoDiario] = field(default_factory=list)
    por_habito: list[MetricaHabito] = field(default_factory=list)

    @property
    def cumplimiento(self) -> int:
        """Porcentaje de hábitos cumplidos sobre programados. La cifra de la portada."""
        if self.habitos_programados == 0:
            return 0
        return round(100 * self.habitos_cumplidos / self.habitos_programados)


def boleta(session: Session, user: User, dias: int = VENTANA_DIAS) -> Boleta:
    hoy = local_today(user.timezone)
    # Hasta ayer: el día en curso todavía no está cerrado y contarlo como fallado a media
    # mañana haría que la boleta empeorase sola cada vez que se abre.
    hasta = hoy - timedelta(days=1)
    desde = hasta - timedelta(days=dias - 1)

    cierres = list(
        session.exec(
            select(DayClose)
            .where(
                DayClose.user_id == user.id,
                col(DayClose.fecha_local) >= desde,
                col(DayClose.fecha_local) <= hasta,
            )
            .order_by(col(DayClose.fecha_local))
        )
    )

    serie = [
        PuntoDiario(
            fecha=c.fecha_local,
            programados=c.habitos_programados,
            cumplidos=c.habitos_cumplidos,
            hp=c.hp_despues,
            racha=c.racha_resultante,
            en_descanso=c.en_descanso,
        )
        for c in cierres
    ]

    activos = [c for c in cierres if not c.en_descanso and c.habitos_programados > 0]
    nivel = scoring.nivel_para_xp(user.xp_total)

    return Boleta(
        desde=desde,
        hasta=hasta,
        dias_con_datos=len(activos),
        dias_perfectos=sum(1 for c in activos if c.dia_perfecto),
        dias_cumplidos=sum(1 for c in activos if c.delta_hp >= 0),
        habitos_programados=sum(c.habitos_programados for c in activos),
        habitos_cumplidos=sum(c.habitos_cumplidos for c in activos),
        xp_ganado=_xp_del_periodo(session, user, desde, hasta, cierres),
        nivel=nivel,
        liga=scoring.liga_de_nivel(nivel),
        racha_actual=user.racha_actual,
        racha_maxima=user.racha_maxima,
        hp_actual=user.hp_actual,
        hp_max=user.hp_max,
        evidencias=_contar_evidencias(session, user, desde, hasta),
        serie=serie,
        por_habito=_por_habito(session, user, desde, hasta),
    )


def _xp_del_periodo(
    session: Session, user: User, desde: date, hasta: date, cierres: list[DayClose]
) -> int:
    """XP de los logs del periodo más los bonus de día perfecto de sus cierres."""
    logs = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
        )
    )
    return sum(log.xp_otorgado for log in logs) + sum(c.xp_bonus for c in cierres)


def _contar_evidencias(session: Session, user: User, desde: date, hasta: date) -> int:
    logs = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
            col(HabitLog.estado) != LogStatus.RECHAZADO,
        )
    )
    return len(list(logs))


def _por_habito(session: Session, user: User, desde: date, hasta: date) -> list[MetricaHabito]:
    """Desglose por hábito, archivados incluidos.

    Los archivados aparecen porque durante parte de la ventana estuvieron activos, y
    esconderlos haría que la suma por hábito no cuadrase con el total de la portada. Es
    exactamente la razón por la que un hábito se archiva en lugar de borrarse
    (DECISIONS.md §4.3).
    """
    habitos = list(session.exec(select(Habit).where(Habit.user_id == user.id)))
    if not habitos:
        return []

    logs_por_habito: dict[int, list[HabitLog]] = {}
    filas = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
            col(HabitLog.estado) != LogStatus.RECHAZADO,
        )
    )
    for fila in filas:
        logs_por_habito.setdefault(fila.habit_id, []).append(fila)

    dias = [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]
    salida: list[MetricaHabito] = []

    for habit in habitos:
        programados = sum(1 for dia in dias if habit.cuenta_el_dia(dia))
        logs = logs_por_habito.get(habit.id, [])
        if programados == 0 and not logs:
            continue

        valores = [log.valor_metrica for log in logs if log.valor_metrica is not None]
        total = sum(valores, Decimal(0)) if valores else None
        salida.append(
            MetricaHabito(
                habit_id=habit.id,
                nombre=habit.nombre,
                dificultad=str(habit.dificultad),
                programados=programados,
                cumplidos=len(logs),
                metrica_nombre=habit.metrica_nombre,
                metrica_unidad=habit.metrica_unidad,
                metrica_total=total,
                metrica_media=(total / len(valores)).quantize(Decimal("0.01")) if valores else None,
            )
        )

    salida.sort(key=lambda m: (-m.cumplidos, m.nombre))
    return salida


# --- Estado del día en curso ---


@dataclass(slots=True)
class ResumenHoy:
    fecha: date
    programados: int
    cumplidos: int
    pendientes: int
    delta_hp_previsto: Decimal
    delta_hp_si_completo: Decimal

    @property
    def dia_completo(self) -> bool:
        return self.programados > 0 and self.pendientes == 0


def resumen_hoy(session: Session, user: User) -> ResumenHoy:
    """Lo que el dashboard necesita saber del día en curso.

    Incluye **los dos deltas**: el que se aplicaría si el día terminase ahora y el que se
    aplicaría completándolo entero. Enseñar solo el primero convierte el panel en un
    marcador de lo perdido; enseñar los dos lo convierte en la razón para levantarse del
    sofá, que es para lo que sirve.
    """
    from app.services import logs as logs_service

    hoy = local_today(user.timezone)
    habitos = logs_service.habitos_del_dia(session, user, hoy)
    logs = logs_service.logs_del_dia(session, user, hoy)
    cumplidos = sum(1 for h in habitos if (log := logs.get(h.id)) and log.cuenta_como_cumplido)

    return ResumenHoy(
        fecha=hoy,
        programados=len(habitos),
        cumplidos=cumplidos,
        pendientes=len(habitos) - cumplidos,
        delta_hp_previsto=scoring.delta_hp(len(habitos), cumplidos),
        delta_hp_si_completo=scoring.delta_hp(len(habitos), len(habitos)),
    )
