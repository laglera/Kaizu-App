"""Contratos del modo descanso y de la tienda de monedas."""

from datetime import date

from pydantic import BaseModel, Field, model_validator


class PeriodoDescansoOut(BaseModel):
    id: int
    desde: date
    hasta: date
    dias: int
    cancelado: bool


class SaldoDescansoOut(BaseModel):
    disponibles: int
    usados: int
    total_anual: int
    # El primer día que la antelación de 24 h permite elegir. Se envía calculado en lugar
    # de dejar que el cliente sume un día: el "mañana" del usuario depende de su zona
    # horaria, y el navegador no siempre está en la que tiene configurada.
    primer_dia_solicitable: date
    periodos: list[PeriodoDescansoOut]


class DescansoRequest(BaseModel):
    desde: date
    hasta: date

    @model_validator(mode="after")
    def rango_coherente(self):
        if self.hasta < self.desde:
            raise ValueError("La fecha de fin no puede ser anterior a la de inicio")
        return self


class ArticuloOut(BaseModel):
    codigo: str
    nombre: str
    descripcion: str
    precio: int
    en_posesion: int
    maximo: int
    asequible: bool
    motivo_no_disponible: str | None


class CompraRequest(BaseModel):
    codigo: str = Field(max_length=32)
