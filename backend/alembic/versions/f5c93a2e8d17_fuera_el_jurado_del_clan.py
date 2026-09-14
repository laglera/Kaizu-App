"""fuera el jurado del clan

Se retira la validación por pares: los votos, el interruptor por clan y el motivo de
revisión `jurado`.

**Lo que esta migración sí decide sobre datos existentes.** La evidencia que estaba
esperando el voto del clan no puede quedarse esperando a un jurado que ya no existe, así
que se aprueba. Es el mismo criterio que el jurado aplicaba solo: lo que nadie miraba en 48
horas se daba por bueno, porque castigar al autor por la inactividad de sus compañeros era
lo único del sistema sobre lo que no tenía ningún control.

No se toca la evidencia que espera moderación por cualquier otro motivo —duplicada,
reportada, implausible—: esa cola sigue existiendo y sigue teniendo a alguien que la mire.

Revision ID: f5c93a2e8d17
Revises: e4b82f0d7169
Create Date: 2026-09-14 11:41:52.338074
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "f5c93a2e8d17"
down_revision: str | None = "e4b82f0d7169"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE habit_log
        SET estado = 'aprobado', motivo_revision = 'ninguna'
        WHERE motivo_revision = 'jurado'
        """
    )
    op.drop_column("clan", "jurado_activo")
    op.drop_index(op.f("ix_peer_vote_votante_id"), table_name="peer_vote")
    op.drop_index(op.f("ix_peer_vote_habit_log_id"), table_name="peer_vote")
    op.drop_index(op.f("ix_peer_vote_clan_id"), table_name="peer_vote")
    op.drop_table("peer_vote")


def downgrade() -> None:
    op.create_table(
        "peer_vote",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("habit_log_id", sa.Integer(), nullable=False),
        sa.Column("votante_id", sa.Integer(), nullable=False),
        sa.Column("clan_id", sa.Integer(), nullable=False),
        sa.Column("voto", sa.String(length=16), nullable=False),
        sa.Column("motivo", sqlmodel.sql.sqltypes.AutoString(length=280), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["clan_id"], ["clan.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["habit_log_id"], ["habit_log.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["votante_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("habit_log_id", "votante_id", name="uq_peer_vote_log_votante"),
    )
    op.create_index(op.f("ix_peer_vote_clan_id"), "peer_vote", ["clan_id"], unique=False)
    op.create_index(op.f("ix_peer_vote_habit_log_id"), "peer_vote", ["habit_log_id"], unique=False)
    op.create_index(op.f("ix_peer_vote_votante_id"), "peer_vote", ["votante_id"], unique=False)
    # Mismo motivo que cuando se creó: `ADD COLUMN NOT NULL` a secas falla en cualquier
    # base de datos que ya tenga clanes, así que estrena `server_default` y se le retira
    # después. La evidencia que esta migración aprobó al subir no vuelve a la cola: no hay
    # forma de saber cuál era suya, y aprobada ya estaba.
    op.add_column(
        "clan",
        sa.Column("jurado_activo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("clan", "jurado_activo", server_default=None)
