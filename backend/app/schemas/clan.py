"""Contratos del clan (Fase 3).

`ClanOut` no incluye el código de invitación. Solo viaja en la respuesta de crearlo o
rotarlo, igual que el del compañero: quien entra en la pantalla del clan no necesita el
enlace, y devolverlo en cada lectura lo dejaría en el historial de cualquiera que abra
las herramientas de desarrollo.
"""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ClanRole
from app.schemas.log import HabitDelDia
from app.schemas.user import UserPublic


class CrearClan(BaseModel):
    nombre: str = Field(min_length=3, max_length=40)
    descripcion: str | None = Field(default=None, max_length=280)

    @field_validator("nombre")
    @classmethod
    def nombre_con_contenido(cls, v: str) -> str:
        """Un nombre de solo espacios pasa `min_length` y deja una tarjeta en blanco."""
        limpio = v.strip()
        if len(limpio) < 3:
            raise ValueError("El nombre del clan necesita al menos 3 caracteres")
        return limpio


class UnirseAClan(BaseModel):
    codigo: str = Field(min_length=8, max_length=128)


class MiembroOut(BaseModel):
    usuario: UserPublic
    rol: ClanRole
    unido_en: datetime


class ClanOut(BaseModel):
    id: int
    nombre: str
    descripcion: str | None
    creado_en: datetime
    max_miembros: int
    # Se envía calculado y no como longitud de `miembros` porque la pantalla de "clan
    # lleno" lo necesita antes de tener la lista.
    num_miembros: int
    soy_lider: bool
    # Si el clan valida por pares (Fase 3). Lo enciende el líder.
    jurado_activo: bool
    miembros: list[MiembroOut]


class EstadoClanOut(BaseModel):
    """`clan` nulo es el estado normal de quien todavía no está en ninguno."""

    clan: ClanOut | None


class InvitacionClanOut(BaseModel):
    """El enlace recién generado. El código en claro solo viaja aquí."""

    codigo: str
    enlace: str


class PreviewClanOut(BaseModel):
    """Qué hay detrás del enlace, antes de entrar."""

    nombre: str
    descripcion: str | None
    num_miembros: int
    max_miembros: int
    lleno: bool


class DiaDeMiembroOut(BaseModel):
    usuario: UserPublic
    # Su día local: dos miembros en husos distintos no comparten "hoy".
    fecha: date
    nivel: int
    racha_actual: int
    hp_actual: str
    hp_max: int
    habitos: list[HabitDelDia]
    # Para explicar un día vacío: sin hábitos elegidos, elegidos hoy o con el día libre.
    habitos_activos: int = 0
    empiezan_el: date | None = None


class DiaDelClanOut(BaseModel):
    clan_id: int
    nombre: str
    miembros: list[DiaDeMiembroOut]
