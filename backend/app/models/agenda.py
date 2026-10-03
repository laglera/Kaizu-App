"""Tareas agendadas para un día concreto (ADR-045).

Una tarea agendada es una nota con fecha que se tacha: «llamar al dentista el jueves».
No es un hábito y **no entra en el juego**: no da XP, no quita vida, no cuenta para la
racha ni para el resumen del día. El juego se apoya en la evidencia (PROJECT.md §1) y en
que la lista activa no se pueda cambiar a última hora (DECISIONS.md §2.4); una tarea que
se escribe y se tacha en el mismo minuto, para cualquier día, rompería las dos cosas.

**Se borra con la cuenta.** `ON DELETE CASCADE` desde `user_account`, como todo lo que
es de una persona (ADR-007).
"""

from datetime import date, datetime

from sqlalchemy import Column, Date, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow

TEXTO_MAX = 120


class TareaAgendada(SQLModel, table=True):
    __tablename__ = "tarea_agendada"
    __table_args__ = (
        # La pregunta es siempre la misma: las tareas de esta persona entre dos fechas.
        Index("ix_tarea_agendada_user_fecha", "user_id", "fecha"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False)
    )
    # Día local, sin hora: se agenda para «el jueves», no para un instante.
    fecha: date = Field(sa_column=Column(Date, nullable=False))
    texto: str = Field(sa_column=Column(String(TEXTO_MAX), nullable=False))
    # Cuándo se tachó. Nulo mientras está pendiente; guardar el instante y no un booleano
    # cuesta lo mismo y deja saber si se hizo el mismo día o se tachó después.
    hecha_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    @property
    def hecha(self) -> bool:
        return self.hecha_en is not None
