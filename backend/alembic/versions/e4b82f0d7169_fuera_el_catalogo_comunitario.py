"""fuera el catalogo comunitario

Se retiran las propuestas de hábitos de la comunidad y sus votos. El catálogo sigue
existiendo: lo que desaparece es la vía por la que se le proponían entradas nuevas.

Los hábitos que ya habían sido aprobados y entraron en `habit_template` se quedan donde
están — son catálogo, no propuestas— y esta migración no los toca.

Revision ID: e4b82f0d7169
Revises: d3a71e6c5b08
Create Date: 2026-09-14 11:22:18.640917
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "e4b82f0d7169"
down_revision: str | None = "d3a71e6c5b08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(op.f("ix_proposal_vote_user_id"), table_name="proposal_vote")
    op.drop_index(op.f("ix_proposal_vote_proposal_id"), table_name="proposal_vote")
    op.drop_table("proposal_vote")
    op.drop_index(op.f("ix_habit_proposal_nombre_normalizado"), table_name="habit_proposal")
    op.drop_index("ix_habit_proposal_estado", table_name="habit_proposal")
    op.drop_index(op.f("ix_habit_proposal_categoria"), table_name="habit_proposal")
    op.drop_index(op.f("ix_habit_proposal_autor_id"), table_name="habit_proposal")
    op.drop_table("habit_proposal")


def downgrade() -> None:
    op.create_table(
        "habit_proposal",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("autor_id", sa.Integer(), nullable=True),
        sa.Column("nombre", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
        sa.Column("descripcion", sqlmodel.sql.sqltypes.AutoString(length=280), nullable=False),
        sa.Column("categoria", sa.String(length=24), nullable=False),
        sa.Column("criterio_exito", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("tipo_evidencia", sa.String(length=16), nullable=False),
        sa.Column("dificultad", sa.String(length=16), nullable=False),
        sa.Column("metrica_nombre", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("metrica_unidad", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column("meta_metrica", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("estado", sa.String(length=16), nullable=False),
        sa.Column("motivo_resolucion", sqlmodel.sql.sqltypes.AutoString(length=280), nullable=True),
        sa.Column("resuelta_por_id", sa.Integer(), nullable=True),
        sa.Column("resuelta_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("template_id", sa.Integer(), nullable=True),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("nombre_normalizado", sa.String(length=80), nullable=False),
        sa.ForeignKeyConstraint(["autor_id"], ["user_account.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resuelta_por_id"], ["user_account.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["habit_template.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_habit_proposal_autor_id"), "habit_proposal", ["autor_id"], unique=False
    )
    op.create_index(
        op.f("ix_habit_proposal_categoria"), "habit_proposal", ["categoria"], unique=False
    )
    op.create_index("ix_habit_proposal_estado", "habit_proposal", ["estado"], unique=False)
    op.create_index(
        op.f("ix_habit_proposal_nombre_normalizado"),
        "habit_proposal",
        ["nombre_normalizado"],
        unique=False,
    )
    op.create_table(
        "proposal_vote",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("proposal_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["habit_proposal.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id", "user_id", name="uq_proposal_vote_proposal_user"),
    )
    op.create_index(
        op.f("ix_proposal_vote_proposal_id"), "proposal_vote", ["proposal_id"], unique=False
    )
    op.create_index(op.f("ix_proposal_vote_user_id"), "proposal_vote", ["user_id"], unique=False)
