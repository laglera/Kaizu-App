"""Contratos de las insignias (Fase 3)."""

from datetime import datetime

from pydantic import BaseModel


class LogroOut(BaseModel):
    slug: str
    nombre: str
    descripcion: str
    desbloqueado: bool
    desbloqueado_en: datetime | None
    # Cuánto lleva de la condición y cuánto hace falta. Se envía también en los bloqueados:
    # "45 de 100 días" es lo que convierte una lista de insignias grises en algo que se
    # puede perseguir.
    progreso: int
    umbral: int


class LogrosOut(BaseModel):
    desbloqueados: int
    total: int
    items: list[LogroOut]
