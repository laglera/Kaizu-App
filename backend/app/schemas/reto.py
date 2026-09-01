"""Contratos de los retos (Fase 3)."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.core import game
from app.models.enums import ChallengeStatus
from app.schemas.user import UserPublic


class CrearReto(BaseModel):
    titulo: str = Field(min_length=3, max_length=60)
    habito_id: int
    dias: int = Field(default=7, ge=game.CHALLENGE_MIN_DAYS, le=game.CHALLENGE_MAX_DAYS)

    @field_validator("titulo")
    @classmethod
    def titulo_con_contenido(cls, v: str) -> str:
        limpio = v.strip()
        if len(limpio) < 3:
            raise ValueError("El reto necesita un título de al menos 3 caracteres")
        return limpio


class AceptarReto(BaseModel):
    codigo: str = Field(min_length=8, max_length=128)
    # El hábito con el que entra quien acepta: cada uno compite con el suyo.
    habito_id: int


class LadoDelReto(BaseModel):
    usuario: UserPublic
    habito: str
    dias_cumplidos: int


class RetoOut(BaseModel):
    id: int
    titulo: str
    dias: int
    estado: ChallengeStatus
    inicio: date | None
    fin: date | None
    yo: LadoDelReto
    rival: LadoDelReto | None
    # `null` mientras está en curso y también en un empate, que es un resultado normal.
    ganador_id: int | None
    soy_el_ganador: bool


class InvitacionRetoOut(BaseModel):
    """El enlace recién creado. El código en claro solo viaja aquí."""

    codigo: str
    enlace: str
    expira_en: datetime


class PreviewRetoOut(BaseModel):
    titulo: str
    dias: int
    retador: UserPublic
    habito_del_retador: str


class EstadoRetosOut(BaseModel):
    activo: RetoOut | None
    invitacion_abierta: InvitacionRetoOut | None
    historial: list[RetoOut]
