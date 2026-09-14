"""fuera los aplausos y el dia del clan

Se retiran los aplausos —los del compañero y los del clan, que compartían tabla— y la
pantalla del día del clan.

El día del **compañero** se queda: sigue siendo una persona a la que se le ve la evidencia.
Lo que desaparece es mirar a las otras cinco del clan, que era la tercera forma de ver lo
mismo.

Revision ID: a7d2c481f93b
Revises: f5c93a2e8d17
Create Date: 2026-09-14 12:03:44.519286
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "a7d2c481f93b"
down_revision: str | None = "f5c93a2e8d17"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(op.f("ix_reaction_user_id"), table_name="reaction")
    op.drop_index(op.f("ix_reaction_habit_log_id"), table_name="reaction")
    op.drop_table("reaction")


def downgrade() -> None:
    op.create_table(
        "reaction",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("habit_log_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=16), nullable=False),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["habit_log_id"], ["habit_log.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("habit_log_id", "user_id", "tipo", name="uq_reaction_log_user_tipo"),
    )
    op.create_index(op.f("ix_reaction_habit_log_id"), "reaction", ["habit_log_id"], unique=False)
    op.create_index(op.f("ix_reaction_user_id"), "reaction", ["user_id"], unique=False)
