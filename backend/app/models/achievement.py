"""Insignias desbloqueadas por cada persona (Fase 3, tarea 5).

Solo se guarda lo conseguido, con su fecha: el catálogo entero vive en
`core/achievements.py` y el estado "aún no lo tienes" es la ausencia de fila. Guardar
también los bloqueados obligaría a insertar catorce filas por usuario nuevo y a
mantenerlas cada vez que el catálogo crezca.

La fecha importa tanto como el hecho: un logro es un recuerdo fechado, y "llevas seis
meses con la insignia de los cien días" dice algo que el booleano no dice.
"""

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class UserAchievement(SQLModel, table=True):
    __tablename__ = "user_achievement"
    __table_args__ = (
        # La restricción es lo que hace idempotente la concesión: el evaluador corre en
        # cada cierre de día y en cada evidencia, e insertar es más barato que comprobar.
        UniqueConstraint("user_id", "slug", name="uq_user_achievement_user_slug"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # El slug del catálogo, no una clave ajena: el catálogo es código, y una tabla espejo
    # sería una segunda fuente de verdad que hay que migrar cada vez que se añada un logro.
    slug: str = Field(sa_column=Column(String(40), nullable=False))

    desbloqueado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
