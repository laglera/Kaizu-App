"""La única interacción social del MVP: aplaudir la evidencia del compañero.

Un solo tipo de reacción y no un catálogo de emojis. Con un compañero y una relación 1:1,
un abanico de reacciones convierte una señal binaria —"te he visto"— en una escala donde
elegir la reacción tibia es un mensaje. El catálogo puede crecer en Fase 3, cuando los
clanes den contexto para matices; el campo `tipo` existe para no migrar la tabla entonces.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app.db.types import TZDateTime, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.habit_log import HabitLog

APLAUSO = "aplauso"


class Reaction(SQLModel, table=True):
    __tablename__ = "reaction"
    # Una reacción por persona y evidencia: aplaudir dos veces no aplaude más fuerte, y
    # sin la restricción el contador sería el número de toques, no el de personas.
    __table_args__ = (
        UniqueConstraint("habit_log_id", "user_id", "tipo", name="uq_reaction_log_user_tipo"),
    )

    id: int | None = Field(default=None, primary_key=True)
    habit_log_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit_log.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    tipo: str = Field(default=APLAUSO, sa_column=Column(String(16), nullable=False))
    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    log: "HabitLog" = Relationship(back_populates="reacciones")
