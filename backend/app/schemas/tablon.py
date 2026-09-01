"""Contratos del tablón del clan (Fase 3)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core import game
from app.schemas.user import UserPublic


class MensajeOut(BaseModel):
    id: int
    # Nulo si quien lo escribió borró su cuenta: el hilo sobrevive a sus autores.
    autor: UserPublic | None
    # Vacío cuando está retirado: el texto no viaja, ni siquiera para no pintarlo.
    texto: str
    creado_en: datetime
    retirado: bool
    puedo_retirarlo: bool


class TablonOut(BaseModel):
    clan_id: int
    nombre: str
    mensajes: list[MensajeOut]


class EscribirMensaje(BaseModel):
    texto: str = Field(min_length=1, max_length=game.CLAN_MESSAGE_MAX_CHARS)
