"""Contratos de la boleta de 30 días y del progreso de nivel."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class PuntoDiarioOut(BaseModel):
    fecha: date
    programados: int
    cumplidos: int
    hp: Decimal
    racha: int
    en_descanso: bool


class MetricaHabitoOut(BaseModel):
    habit_id: int
    nombre: str
    dificultad: str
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
    dias_cumplidos: int
    habitos_programados: int
    habitos_cumplidos: int
    cumplimiento: int
    xp_ganado: int
    nivel: int
    liga: str
    racha_actual: int
    racha_maxima: int
    hp_actual: Decimal
    hp_max: int
    evidencias: int
    serie: list[PuntoDiarioOut]
    por_habito: list[MetricaHabitoOut]


class ProgresoNivelOut(BaseModel):
    """Lo que dibuja la barra de nivel del HUD.

    `xp_del_nivel` y `xp_para_siguiente` valen 0 en el nivel máximo: no hay siguiente
    nivel, y devolver un denominador inventado dejaría la barra congelada a media altura.
    """

    nivel: int
    liga: str
    xp_total: int
    xp_del_nivel: int
    xp_para_siguiente: int
