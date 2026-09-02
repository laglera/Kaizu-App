"""Contratos de la analítica avanzada (Fase 4, tarea 3)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class SemanaOut(BaseModel):
    inicio: date
    programados: int
    cumplidos: int
    porcentaje: int
    xp: int
    # Cuántos días de esa semana tienen cierre. La semana en curso llega incompleta, y sin
    # este dato la interfaz dibujaría una caída que solo significa que hoy es martes.
    dias_con_datos: int


class DiaSemanaOut(BaseModel):
    dia: int
    nombre: str
    programados: int
    cumplidos: int
    porcentaje: int


class DiaCalendarioOut(BaseModel):
    fecha: date
    programados: int
    cumplidos: int
    porcentaje: int
    en_descanso: bool


class TendenciaHabitoOut(BaseModel):
    habit_id: int
    nombre: str
    porcentaje: int
    # `None` cuando el hábito no existía en el periodo anterior: no hay nada con lo que
    # comparar, y un 0% de partida convertiría a todo hábito nuevo en una mejora enorme.
    porcentaje_anterior: int | None
    delta: int | None
    cumplidos: int
    programados: int
    metrica_nombre: str | None
    metrica_unidad: str | None
    metrica_total: Decimal | None


class AnaliticaOut(BaseModel):
    desde: date
    hasta: date
    dias: int
    dias_con_datos: int
    cumplimiento: int
    cumplimiento_anterior: int | None
    delta_cumplimiento: int | None
    dias_perfectos: int
    xp_ganado: int
    xp_anterior: int | None
    evidencias: int
    mejor_dia: DiaSemanaOut | None
    peor_dia: DiaSemanaOut | None
    semanas: list[SemanaOut]
    por_dia_semana: list[DiaSemanaOut]
    calendario: list[DiaCalendarioOut]
    por_habito: list[TendenciaHabitoOut]
