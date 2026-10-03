"""Contratos de la boleta: el historial de días y el resumen por hábito."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class PuntoDiarioOut(BaseModel):
    fecha: date
    programados: int
    cumplidos: int


class MetricaHabitoOut(BaseModel):
    habit_id: int
    nombre: str
    programados: int
    cumplidos: int
    porcentaje: int
    metrica_nombre: str | None
    metrica_unidad: str | None
    metrica_total: Decimal | None
    metrica_media: Decimal | None


class BoletaOut(BaseModel):
    desde: date
    hasta: date
    dias_con_datos: int
    dias_perfectos: int
    habitos_programados: int
    habitos_cumplidos: int
    cumplimiento: int
    evidencias: int
    serie: list[PuntoDiarioOut]
    por_habito: list[MetricaHabitoOut]
