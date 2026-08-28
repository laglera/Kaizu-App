"""Avisos in-app. El push llega en Fase 3.

Se persisten en lugar de calcularse al vuelo porque la mitad de ellos describen algo que
ya pasó y no se puede deducir del estado actual: que la racha se rompió anoche, que el
escudo absorbió el fallo, que el compañero completó su día. Cuando el usuario abre la app
a media mañana, el estado ya no cuenta esa historia.

El texto se guarda escrito, no como una plantilla con parámetros. Una notificación es un
hecho fechado: si el copy cambia el mes que viene, los avisos viejos deben seguir diciendo
lo que dijeron. El `payload` guarda además los datos crudos, para que la interfaz pueda
enlazar al hábito o al compañero correspondiente.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Column, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import JSONVariant, StrEnumType, TZDateTime, utcnow
from app.models.enums import NotificationType


class Notification(SQLModel, table=True):
    __tablename__ = "notification"
    __table_args__ = (
        # La consulta que importa es "no leídas de este usuario, las más nuevas primero".
        Index("ix_notification_user_leida", "user_id", "leida_en"),
        # Clave de deduplicación: el recordatorio diario no puede llegar dos veces si el
        # worker recupera un backlog (mismo criterio que `scheduler_run`).
        Index("ix_notification_user_dedupe", "user_id", "dedupe_key", unique=True),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    tipo: NotificationType = Field(
        sa_column=Column(StrEnumType(NotificationType, 32), nullable=False)
    )
    titulo: str = Field(max_length=120)
    cuerpo: str = Field(max_length=400)
    payload: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONVariant))

    # Nulo para los avisos que no se repiten. El índice único es parcial de hecho: en
    # Postgres y en SQLite, varios NULL no colisionan entre sí.
    dedupe_key: str | None = Field(default=None, sa_column=Column(String(96)))

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    leida_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def leida(self) -> bool:
        return self.leida_en is not None
