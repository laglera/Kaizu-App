"""Contratos del compañero y de los avisos in-app."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import BuddyStatus, NotificationType
from app.schemas.log import HabitDelDia
from app.schemas.user import UserPublic


class InvitacionOut(BaseModel):
    """La invitación recién creada. `codigo` solo viaja aquí, una vez.

    En la base de datos queda su SHA-256, así que esta respuesta es el único momento en
    que el código existe en claro: si el usuario cierra la pestaña, genera otra.
    """

    codigo: str
    enlace: str
    expira_en: datetime


class InvitacionPendienteOut(BaseModel):
    """Estado de la invitación abierta, sin el código: ya se entregó una vez."""

    creada_en: datetime
    expira_en: datetime


class InvitacionPreviewOut(BaseModel):
    """Quién invita, para la pantalla que abre el enlace antes de decidir."""

    solicitante: UserPublic
    expira_en: datetime


class BuddyEstadoOut(BaseModel):
    estado: BuddyStatus | None
    companero: UserPublic | None
    desde: datetime | None
    invitacion_pendiente: InvitacionPendienteOut | None


class DiaDelCompaneroOut(BaseModel):
    companero: UserPublic
    # Su día local, que puede no ser el nuestro si vive en otro huso.
    fecha: date
    hp_actual: str
    hp_max: int
    habitos: list[HabitDelDia]
    # Para explicar un día vacío: sin hábitos elegidos, elegidos hoy o con el día libre.
    habitos_activos: int = 0
    empiezan_el: date | None = None


class AceptarInvitacion(BaseModel):
    codigo: str = Field(min_length=8, max_length=128)


class ReaccionOut(BaseModel):
    habit_log_id: int
    aplausos: int
    he_aplaudido: bool


class NotificacionOut(BaseModel):
    id: int
    tipo: NotificationType
    titulo: str
    cuerpo: str
    payload: dict[str, Any] | None
    creada_en: datetime
    leida: bool


class NotificacionesOut(BaseModel):
    no_leidas: int
    items: list[NotificacionOut]


class MarcarLeidas(BaseModel):
    """`None` marca todas. Una lista vacía no marca ninguna, que es distinto."""

    ids: list[int] | None = None
