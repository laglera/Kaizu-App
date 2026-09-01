"""Contratos de la boleta compartida (Fase 3)."""

from datetime import datetime

from pydantic import BaseModel


class BoletaCompartidaOut(BaseModel):
    """El enlace vivo. A diferencia de las invitaciones, el slug sí se reexpone en cada
    lectura: no es un secreto que autoriza nada, es la URL que la persona quiere volver a
    copiar."""

    slug: str
    enlace: str
    creada_en: datetime


class EstadoCompartirOut(BaseModel):
    compartida: BoletaCompartidaOut | None


class TarjetaPublicaOut(BaseModel):
    """Lo que ve quien abre el enlace, con o sin cuenta. Solo agregados."""

    nombre: str
    desde: str
    hasta: str
    dias_con_datos: int
    dias_perfectos: int
    cumplimiento: int
    habitos_cumplidos: int
    evidencias: int
    nivel: int
    racha_actual: int
    racha_maxima: int
