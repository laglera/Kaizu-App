"""Voto del jurado: qué opina un miembro del clan sobre la evidencia de otro (Fase 3).

**Anónimo hacia fuera, identificado por dentro.** El autor de la evidencia nunca sabe
quién votó qué —saberlo convierte cada veredicto en un asunto personal dentro de un grupo
de seis— pero la fila guarda el votante, porque sin él no se puede impedir el voto doble
ni responder a un abuso del sistema. La privacidad es de la pantalla; la trazabilidad, de
la base de datos.

**Un voto por persona y evidencia**, garantizado por el índice único. Como con las
reacciones, sin la restricción el recuento sería el número de toques y no el de personas.
"""

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import VotoJurado


class PeerVote(SQLModel, table=True):
    __tablename__ = "peer_vote"
    __table_args__ = (
        UniqueConstraint("habit_log_id", "votante_id", name="uq_peer_vote_log_votante"),
    )

    id: int | None = Field(default=None, primary_key=True)
    habit_log_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit_log.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    votante_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # El clan en el que se emitió. Se guarda aunque se pueda deducir del votante porque la
    # pertenencia cambia: quien votó ayer puede haberse ido hoy, y el veredicto tiene que
    # seguir explicándose dentro del clan donde ocurrió.
    clan_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("clan.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    voto: VotoJurado = Field(sa_column=Column(StrEnumType(VotoJurado, 16), nullable=False))
    # Obligatorio para el "no válida" y opcional para el "válida": rechazar el trabajo de
    # alguien sin decir por qué es la forma más rápida de que el jurado se sienta un
    # castigo. Lo exige el servicio, no la columna, porque es una regla de producto.
    motivo: str | None = Field(default=None, max_length=280)

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
