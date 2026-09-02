"""Sugerencias de ajuste de dificultad (Fase 4, tarea 1).

Una fila por propuesta, y las resueltas **no se borran**. La lista de lo que se aceptó y
lo que se descartó es el único dato que puede decir si los umbrales de `core/adaptive.py`
están bien puestos: un sistema que propone y no mira cuánto se le hace caso es un sistema
que no se puede calibrar.

Se guarda también el estado de partida —la dificultad y la meta que tenía el hábito en ese
momento—, no solo lo propuesto. Sin eso, una propuesta aceptada hace tres meses no se
puede leer: el hábito ya no está como estaba y la fila diría "subir a 45 minutos" sin
decir desde dónde.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Column, ForeignKey, Index, Integer, Numeric
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import Difficulty, EstadoSugerencia, MotivoAjuste, SentidoAjuste


class HabitSuggestion(SQLModel, table=True):
    __tablename__ = "habit_suggestion"
    __table_args__ = (
        # La pantalla pregunta siempre lo mismo: "qué tiene pendiente esta persona".
        Index("ix_habit_suggestion_user_estado", "user_id", "estado"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # CASCADE y no SET NULL: una propuesta sobre un hábito que ya no existe no se puede
    # ni aceptar ni leer. Es el único sitio de todo el modelo donde borrar es lo correcto,
    # porque la fila no cuenta nada del histórico del usuario, solo de una decisión que
    # ya no se le puede ofrecer.
    habit_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    sentido: SentidoAjuste = Field(sa_column=Column(StrEnumType(SentidoAjuste, 16), nullable=False))
    motivo: MotivoAjuste = Field(sa_column=Column(StrEnumType(MotivoAjuste, 24), nullable=False))

    dificultad_actual: Difficulty = Field(
        sa_column=Column(StrEnumType(Difficulty, 16), nullable=False)
    )
    dificultad_nueva: Difficulty | None = Field(
        default=None, sa_column=Column(StrEnumType(Difficulty, 16))
    )
    meta_actual: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))
    meta_nueva: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))

    # El porqué, en cifras: "20 de 21 días" es lo que hace que la propuesta se entienda.
    ratio_porcentaje: int = Field(ge=0, le=100)
    dias_observados: int = Field(ge=0)

    estado: EstadoSugerencia = Field(
        default=EstadoSugerencia.PENDIENTE,
        sa_column=Column(StrEnumType(EstadoSugerencia, 16), nullable=False),
    )
    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    resuelta_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
