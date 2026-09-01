"""Contratos de la competición semanal (Fase 3)."""

from datetime import date

from pydantic import BaseModel

from app.models.enums import Division, MovimientoDivision
from app.schemas.user import UserPublic


class PuestoOut(BaseModel):
    posicion: int
    usuario: UserPublic
    xp: int
    # Marca la fila de quien mira: en una tabla de veinte nombres, encontrarse a uno mismo
    # sin ayuda es el trabajo que la pantalla debería estar haciendo.
    soy_yo: bool


class ClasificacionOut(BaseModel):
    temporada: int
    inicio: date
    fin: date
    abierta: bool
    division: Division
    mi_posicion: int | None
    mi_xp: int
    # Cuántos suben y bajan al cerrar, para que la tabla pueda dibujar las dos líneas.
    suben: int
    bajan: int
    puestos: list[PuestoOut]


class ResultadoTemporadaOut(BaseModel):
    temporada: int
    division: Division
    posicion: int | None
    xp_final: int
    movimiento: MovimientoDivision | None
