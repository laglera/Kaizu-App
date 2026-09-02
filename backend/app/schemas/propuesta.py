"""Contratos de las propuestas de hábitos para el catálogo (Fase 4, tarea 5)."""

from datetime import datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.models.enums import Difficulty, EstadoPropuesta, EvidenceType, HabitCategory


class PropuestaCreate(BaseModel):
    """Lo mismo que se pide para un hábito propio, más la categoría del catálogo.

    Sin `checkbox` entre los tipos de evidencia: el catálogo es lo que la aplicación
    recomienda, y recomendar un hábito que se marca sin demostrar nada contradice el
    principio del que vive el producto (PROJECT.md §1).
    """

    nombre: str = Field(min_length=3, max_length=80)
    descripcion: str = Field(min_length=10, max_length=280)
    categoria: HabitCategory
    criterio_exito: str = Field(min_length=10, max_length=200)
    tipo_evidencia: EvidenceType
    dificultad: Difficulty = Difficulty.MEDIO
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    meta_metrica: Decimal | None = Field(default=None, gt=0, le=Decimal(99999999))

    @model_validator(mode="after")
    def coherencia(self) -> Self:
        if self.tipo_evidencia is EvidenceType.CHECKBOX:
            raise ValueError("Un hábito del catálogo tiene que poder demostrarse")
        if self.tipo_evidencia is EvidenceType.DISPOSITIVO:
            raise ValueError("La verificación automática se configura en cada hábito, no aquí")
        if bool(self.metrica_nombre) != bool(self.metrica_unidad):
            raise ValueError("La métrica necesita nombre y unidad, o ninguno de los dos")
        if self.meta_metrica is not None and not self.metrica_nombre:
            raise ValueError("El objetivo necesita una métrica que medir")
        return self


class PropuestaOut(BaseModel):
    id: int
    nombre: str
    descripcion: str
    categoria: HabitCategory
    criterio_exito: str
    tipo_evidencia: EvidenceType
    dificultad: Difficulty
    metrica_nombre: str | None
    metrica_unidad: str | None
    meta_metrica: Decimal | None
    estado: EstadoPropuesta
    # `None` cuando quien la propuso ha borrado su cuenta: la propuesta sobrevive sin
    # autor visible, que es lo que corresponde.
    autor: str | None
    votos: int
    he_votado: bool
    # Con apoyo suficiente para mirarla ya. No la aprueba: eso lo decide una persona.
    destacada: bool
    motivo_resolucion: str | None
    creada_en: datetime
    resuelta_en: datetime | None


class PropuestasOut(BaseModel):
    """Lo abierto y lo ya decidido.

    Las resueltas viajan también, y no es relleno: un buzón donde solo se ven las
    peticiones pendientes parece un buzón sin nadie al otro lado.
    """

    votos_para_destacar: int
    puedo_proponer: bool
    abiertas: list[PropuestaOut]
    resueltas: list[PropuestaOut]


class RechazoRequest(BaseModel):
    motivo: str = Field(min_length=5, max_length=280)
