"""Analítica avanzada: la tendencia, no la foto (Fase 4, tarea 3).

La boleta de la Fase 2 contesta "cómo me ha ido este mes". Esto contesta otras tres, que
son las que hacen falta para cambiar algo:

- **¿Voy a mejor o a peor?** Cada periodo se compara con el inmediatamente anterior del
  mismo tamaño. Un 72% de cumplimiento no dice nada solo; "72%, siete puntos más que el
  mes pasado" sí.
- **¿Qué día se me cae?** El desglose por día de la semana es lo que enseña que los
  domingos son el agujero, y eso se arregla cambiando qué días está programado un hábito,
  que es una acción concreta.
- **¿Qué hábito me está costando?** El mismo antes/después, por hábito. Es la entrada
  natural a la dificultad adaptativa de la tarea 1.

**De dónde salen los datos.** Del cierre de día, igual que la boleta y por la misma razón:
guarda lo que pasó *con la configuración de entonces*, y recalcular hoy usaría los hábitos
de ahora. Las métricas por hábito sí salen de los logs, que es donde vive `valor_metrica`.

**Los días sin cierre no son días fallados.** Son días sin datos: anteriores al registro,
o fuera de la ventana de recuperación del worker. Contarlos como ceros haría que la
tendencia de alguien que se registró hace dos semanas apareciera catastrófica.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select

from app.core.time import local_today
from app.models.day_close import DayClose
from app.models.enums import LogStatus
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.user import User

# La única ventana de la analítica: el mes, la misma que la boleta. Las de 90 días y un
# año existieron mientras hubo suscripción que las vendiera; sin ella, tres ventanas eran
# tres formas de mirar lo mismo y una pregunta más que contestar al entrar.
VENTANA_DIAS = 30

# Días de la semana en el orden en que se leen, 0 = lunes como en `date.weekday()`.
DIAS_SEMANA = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")


@dataclass(slots=True)
class PuntoSemana:
    """Una semana natural, de lunes a domingo."""

    inicio: date
    programados: int
    cumplidos: int
    xp: int
    dias_con_datos: int

    @property
    def porcentaje(self) -> int:
        return round(100 * self.cumplidos / self.programados) if self.programados else 0


@dataclass(slots=True)
class PuntoDiaSemana:
    dia: int  # 0 = lunes
    nombre: str
    programados: int
    cumplidos: int

    @property
    def porcentaje(self) -> int:
        return round(100 * self.cumplidos / self.programados) if self.programados else 0


@dataclass(slots=True)
class DiaCalendario:
    fecha: date
    programados: int
    cumplidos: int
    en_descanso: bool

    @property
    def porcentaje(self) -> int:
        return round(100 * self.cumplidos / self.programados) if self.programados else 0


@dataclass(slots=True)
class TendenciaHabito:
    """Un hábito comparado consigo mismo: cómo va ahora y cómo iba antes."""

    habit_id: int
    nombre: str
    porcentaje: int
    porcentaje_anterior: int | None
    cumplidos: int
    programados: int
    metrica_nombre: str | None
    metrica_unidad: str | None
    metrica_total: Decimal | None

    @property
    def delta(self) -> int | None:
        if self.porcentaje_anterior is None:
            return None
        return self.porcentaje - self.porcentaje_anterior


@dataclass(slots=True)
class Analitica:
    desde: date
    hasta: date
    dias: int
    dias_con_datos: int
    cumplimiento: int
    # El mismo dato en el periodo anterior de igual tamaño. `None` cuando no hay histórico
    # suficiente: inventarse un 0% haría que todo el mundo estrenase la pantalla con una
    # caída espectacular.
    cumplimiento_anterior: int | None
    dias_perfectos: int
    xp_ganado: int
    xp_anterior: int | None
    evidencias: int
    semanas: list[PuntoSemana] = field(default_factory=list)
    por_dia_semana: list[PuntoDiaSemana] = field(default_factory=list)
    calendario: list[DiaCalendario] = field(default_factory=list)
    por_habito: list[TendenciaHabito] = field(default_factory=list)

    @property
    def delta_cumplimiento(self) -> int | None:
        if self.cumplimiento_anterior is None:
            return None
        return self.cumplimiento - self.cumplimiento_anterior

    @property
    def mejor_dia(self) -> PuntoDiaSemana | None:
        """El día de la semana que mejor se cumple, entre los que tienen datos."""
        candidatos = [d for d in self.por_dia_semana if d.programados > 0]
        return max(candidatos, key=lambda d: d.porcentaje) if candidatos else None

    @property
    def peor_dia(self) -> PuntoDiaSemana | None:
        candidatos = [d for d in self.por_dia_semana if d.programados > 0]
        return min(candidatos, key=lambda d: d.porcentaje) if candidatos else None


def analitica(session: Session, user: User, dias: int = VENTANA_DIAS) -> Analitica:
    hoy = local_today(user.timezone)
    # Hasta ayer, como la boleta: el día en curso no está cerrado, y contarlo como fallado
    # a media mañana haría que la tendencia empeorase sola cada vez que se abre.
    hasta = hoy - timedelta(days=1)
    desde = hasta - timedelta(days=dias - 1)
    desde_anterior = desde - timedelta(days=dias)
    hasta_anterior = desde - timedelta(days=1)

    cierres = _cierres(session, user, desde, hasta)
    anteriores = _cierres(session, user, desde_anterior, hasta_anterior)

    activos = [c for c in cierres if not c.en_descanso and c.habitos_programados > 0]
    xp = _xp(session, user, desde, hasta, cierres)

    return Analitica(
        desde=desde,
        hasta=hasta,
        dias=dias,
        dias_con_datos=len(activos),
        cumplimiento=_porcentaje(activos),
        cumplimiento_anterior=(
            _porcentaje([c for c in anteriores if not c.en_descanso and c.habitos_programados > 0])
            if anteriores
            else None
        ),
        dias_perfectos=sum(1 for c in activos if c.habitos_cumplidos >= c.habitos_programados),
        xp_ganado=xp,
        xp_anterior=(
            _xp(session, user, desde_anterior, hasta_anterior, anteriores) if anteriores else None
        ),
        evidencias=_contar_logs(session, user, desde, hasta),
        semanas=_por_semana(cierres, session, user),
        por_dia_semana=_por_dia_semana(activos),
        calendario=[
            DiaCalendario(
                fecha=c.fecha_local,
                programados=c.habitos_programados,
                cumplidos=c.habitos_cumplidos,
                en_descanso=c.en_descanso,
            )
            for c in cierres
        ],
        por_habito=_por_habito(session, user, desde, hasta, desde_anterior, hasta_anterior),
    )


# --- Piezas ---


def _cierres(session: Session, user: User, desde: date, hasta: date) -> list[DayClose]:
    return list(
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


def _porcentaje(cierres: list[DayClose]) -> int:
    programados = sum(c.habitos_programados for c in cierres)
    if programados == 0:
        return 0
    return round(100 * sum(c.habitos_cumplidos for c in cierres) / programados)


def _xp(session: Session, user: User, desde: date, hasta: date, cierres: list[DayClose]) -> int:
    logs = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
        )
    )
    return sum(log.xp_otorgado for log in logs) + sum(c.xp_bonus for c in cierres)


def _contar_logs(session: Session, user: User, desde: date, hasta: date) -> int:
    filas = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
            col(HabitLog.estado) != LogStatus.RECHAZADO,
        )
    )
    return len(list(filas))


def _por_semana(cierres: list[DayClose], session: Session, user: User) -> list[PuntoSemana]:
    """Agrupa por semana natural, de lunes a domingo.

    Semanas naturales y no bloques de siete días desde el principio de la ventana: la
    gente organiza su vida en semanas de calendario, y "la semana del 3 de marzo" se puede
    recordar mientras que "los días 15 al 21 de la ventana" no.

    La semana en curso —la del día que se está mirando— aparece con los días que lleve. Se
    marca con `dias_con_datos` para que la interfaz pueda decir que aún no ha terminado, en
    lugar de dibujar una caída que solo significa que hoy es martes.
    """
    if not cierres:
        return []

    xp_por_dia = _xp_por_dia(session, user, cierres[0].fecha_local, cierres[-1].fecha_local)
    semanas: dict[date, PuntoSemana] = {}

    for cierre in cierres:
        lunes = cierre.fecha_local - timedelta(days=cierre.fecha_local.weekday())
        punto = semanas.setdefault(
            lunes, PuntoSemana(inicio=lunes, programados=0, cumplidos=0, xp=0, dias_con_datos=0)
        )
        punto.xp += xp_por_dia.get(cierre.fecha_local, 0) + cierre.xp_bonus
        if cierre.en_descanso or cierre.habitos_programados == 0:
            continue
        punto.programados += cierre.habitos_programados
        punto.cumplidos += cierre.habitos_cumplidos
        punto.dias_con_datos += 1

    return [semanas[clave] for clave in sorted(semanas)]


def _xp_por_dia(session: Session, user: User, desde: date, hasta: date) -> dict[date, int]:
    filas = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
        )
    )
    totales: dict[date, int] = {}
    for fila in filas:
        totales[fila.fecha_local] = totales.get(fila.fecha_local, 0) + fila.xp_otorgado
    return totales


def _por_dia_semana(cierres: list[DayClose]) -> list[PuntoDiaSemana]:
    puntos = [
        PuntoDiaSemana(dia=n, nombre=nombre, programados=0, cumplidos=0)
        for n, nombre in enumerate(DIAS_SEMANA)
    ]
    for cierre in cierres:
        punto = puntos[cierre.fecha_local.weekday()]
        punto.programados += cierre.habitos_programados
        punto.cumplidos += cierre.habitos_cumplidos
    return puntos


def _por_habito(
    session: Session,
    user: User,
    desde: date,
    hasta: date,
    desde_anterior: date,
    hasta_anterior: date,
) -> list[TendenciaHabito]:
    """Cada hábito comparado consigo mismo entre los dos periodos.

    Incluye los archivados que estuvieron activos parte de la ventana, por la misma razón
    que la boleta: esconderlos haría que la suma por hábito no cuadrase con el total.
    """
    habitos = list(session.exec(select(Habit).where(Habit.user_id == user.id)))
    if not habitos:
        return []

    logs_actual = _logs_por_habito(session, user, desde, hasta)
    logs_previo = _logs_por_habito(session, user, desde_anterior, hasta_anterior)

    dias_actual = _rango(desde, hasta)
    dias_previo = _rango(desde_anterior, hasta_anterior)

    salida: list[TendenciaHabito] = []
    for habit in habitos:
        programados = sum(1 for dia in dias_actual if habit.cuenta_el_dia(dia))
        logs = logs_actual.get(habit.id, [])
        if programados == 0 and not logs:
            continue

        programados_previo = sum(1 for dia in dias_previo if habit.cuenta_el_dia(dia))
        previos = logs_previo.get(habit.id, [])
        valores = [log.valor_metrica for log in logs if log.valor_metrica is not None]

        salida.append(
            TendenciaHabito(
                habit_id=habit.id,
                nombre=habit.nombre,
                porcentaje=round(100 * len(logs) / programados) if programados else 0,
                porcentaje_anterior=(
                    round(100 * len(previos) / programados_previo) if programados_previo else None
                ),
                cumplidos=len(logs),
                programados=programados,
                metrica_nombre=habit.metrica_nombre,
                metrica_unidad=habit.metrica_unidad,
                metrica_total=sum(valores, Decimal(0)) if valores else None,
            )
        )

    salida.sort(key=lambda h: (-h.porcentaje, h.nombre))
    return salida


def _logs_por_habito(
    session: Session, user: User, desde: date, hasta: date
) -> dict[int, list[HabitLog]]:
    filas = session.exec(
        select(HabitLog).where(
            HabitLog.user_id == user.id,
            col(HabitLog.fecha_local) >= desde,
            col(HabitLog.fecha_local) <= hasta,
            col(HabitLog.estado) != LogStatus.RECHAZADO,
        )
    )
    agrupados: dict[int, list[HabitLog]] = {}
    for fila in filas:
        agrupados.setdefault(fila.habit_id, []).append(fila)
    return agrupados


def _rango(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]


# --- Exportación ---


def semanas_csv(session: Session, user: User, dias: int = 365) -> str:
    """El agregado semanal en CSV.

    Un tercer fichero de exportación y no una columna más en los que ya había: los otros
    dos son el detalle —un registro por fila, un día por fila— y este es el resumen que
    una persona quiere pegar en una hoja de cálculo para dibujar su propia gráfica.
    """
    import csv
    import io

    datos = analitica(session, user, dias)
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(
        ["semana", "dias_con_datos", "habitos_programados", "habitos_cumplidos", "porcentaje", "xp"]
    )
    for semana in datos.semanas:
        escritor.writerow(
            [
                semana.inicio.isoformat(),
                semana.dias_con_datos,
                semana.programados,
                semana.cumplidos,
                semana.porcentaje,
                semana.xp,
            ]
        )
    return salida.getvalue()
