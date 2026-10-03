"""Contratos de la agenda por días (ADR-045)."""

from datetime import date

from pydantic import BaseModel, Field

from app.models.agenda import TEXTO_MAX


class TareaAgendadaOut(BaseModel):
    id: int
    fecha: date
    texto: str
    hecha: bool


class AgendarTarea(BaseModel):
    fecha: date
    texto: str = Field(min_length=1, max_length=TEXTO_MAX)


class MarcarTarea(BaseModel):
    hecha: bool
