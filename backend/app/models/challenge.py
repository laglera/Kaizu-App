"""Retos: dos personas, un hábito y un plazo (Fase 3, tarea 4).

**Un reto no es un clan pequeño.** El clan mira lo que haces cada día; un reto pregunta
una sola cosa —"¿aguantas X días seguidos con este hábito?"— y se acaba. Esa caducidad es
la razón de que exista: la presión social permanente cansa, y un compromiso con fecha de
fin es más fácil de aceptar que uno indefinido.

**Cada participante trae su propio hábito.** Se reta a "salir a correr veinte días", no a
compartir un hábito: el criterio de éxito de cada uno es el suyo, con su dificultad y su
evidencia, y forzar un hábito común obligaría a decidir cuál de los dos manda.

**El progreso se cuenta al leer, no se acumula.** Es el mismo criterio que las ligas: los
días cumplidos salen de contar `habit_log` en el rango del reto, así que retirar una
evidencia lo descuenta solo. Un contador incremental habría que corregirlo desde el
jurado y desde moderación, y el primero que se olvidara daría por ganado un reto con
evidencia ya retirada.
"""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import ChallengeStatus


class Challenge(SQLModel, table=True):
    __tablename__ = "challenge"
    __table_args__ = (
        Index("ix_challenge_retador_estado", "retador_id", "estado"),
        Index("ix_challenge_retado_estado", "retado_id", "estado"),
        CheckConstraint("dias >= 1", name="ck_challenge_dias"),
        # Retarse a uno mismo daría un rival que siempre empata.
        CheckConstraint("retador_id <> retado_id", name="ck_challenge_distintos"),
    )

    id: int | None = Field(default=None, primary_key=True)

    retador_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # Nulo hasta que alguien acepta: igual que en la invitación de compañero, el enlace se
    # genera antes de saber quién lo va a abrir.
    retado_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="CASCADE"), index=True),
    )

    # El hábito con el que compite cada uno. El del retado se rellena al aceptar, porque
    # es entonces cuando elige con cuál entra.
    habito_retador_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    habito_retado_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("habit.id", ondelete="CASCADE")),
    )

    titulo: str = Field(sa_column=Column(String(60), nullable=False))
    dias: int = Field(default=7, ge=1)

    estado: ChallengeStatus = Field(
        default=ChallengeStatus.PENDIENTE,
        sa_column=Column(StrEnumType(ChallengeStatus, 16), nullable=False),
    )

    # SHA-256 del código de invitación. Mismo criterio que el compañero y el clan: quien
    # lea una copia de la base de datos no puede meterse en un reto ajeno.
    codigo_hash: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))

    # Las fechas se fijan al aceptar, no al crear: un reto que empieza a contar mientras la
    # invitación duerme en un chat regala días al que la mandó.
    inicio: date | None = Field(default=None, sa_column=Column(Date))
    fin: date | None = Field(default=None, sa_column=Column(Date))

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    aceptado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    cerrado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Quién ganó. Nulo en un empate, que es un resultado normal y no un error.
    ganador_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )

    @property
    def en_curso(self) -> bool:
        return self.estado is ChallengeStatus.ACTIVO

    def rival_de(self, user_id: int) -> int | None:
        if user_id == self.retador_id:
            return self.retado_id
        if user_id == self.retado_id:
            return self.retador_id
        return None

    def habito_de(self, user_id: int) -> int | None:
        if user_id == self.retador_id:
            return self.habito_retador_id
        if user_id == self.retado_id:
            return self.habito_retado_id
        return None
