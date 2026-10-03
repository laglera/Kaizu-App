"""agenda por dias

Tareas sueltas con fecha, que se agendan desde el calendario del panel y se tachan. No
entran en el juego: ni XP, ni vida, ni racha (ADR-045).

Revision ID: b81e4f2c9a30
Revises: a7d2c481f93b
Create Date: 2026-10-03 17:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "b81e4f2c9a30"
down_revision: str | None = "a7d2c481f93b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tarea_agendada",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("texto", sa.String(length=120), nullable=False),
        sa.Column("hecha_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_tarea_agendada_user_fecha", "tarea_agendada", ["user_id", "fecha"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_tarea_agendada_user_fecha", table_name="tarea_agendada")
    op.drop_table("tarea_agendada")
