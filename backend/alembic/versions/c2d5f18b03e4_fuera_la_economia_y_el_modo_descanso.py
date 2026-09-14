"""fuera la economia y el modo descanso

Se retiran las monedas, la tienda, el escudo de racha y los días de descanso. Con ellos se
van las tres columnas del cierre de día que solo servían para contarlos.

La bajada recrea el esquema con los valores por defecto, no los saldos: nadie vuelve a
tener las monedas que tenía, porque lo que las generaba ya no existe.

Revision ID: c2d5f18b03e4
Revises: b1c4e07a91d2
Create Date: 2026-09-14 10:48:07.114522
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "c2d5f18b03e4"
down_revision: str | None = "b1c4e07a91d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("user_account", "coins")
    op.drop_column("user_account", "escudos_racha")
    op.drop_column("day_close", "escudo_usado")
    op.drop_column("day_close", "coins_otorgadas")
    op.drop_column("day_close", "en_descanso")
    op.drop_index(op.f("ix_rest_period_user_id"), table_name="rest_period")
    op.drop_index("ix_rest_period_user_fechas", table_name="rest_period")
    op.drop_table("rest_period")


def downgrade() -> None:
    op.create_table(
        "rest_period",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=False),
        sa.Column("solicitado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelado_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("hasta >= desde", name="ck_rest_period_orden"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_rest_period_user_fechas", "rest_period", ["user_id", "desde", "hasta"], unique=False
    )
    op.create_index(op.f("ix_rest_period_user_id"), "rest_period", ["user_id"], unique=False)
    # Todas son NOT NULL sobre tablas con filas: estrenan `server_default` y se les retira
    # después, igual que cuando se crearon.
    op.add_column(
        "day_close", sa.Column("en_descanso", sa.Boolean(), nullable=False, server_default="false")
    )
    op.add_column(
        "day_close", sa.Column("coins_otorgadas", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "day_close", sa.Column("escudo_usado", sa.Boolean(), nullable=False, server_default="false")
    )
    op.add_column(
        "user_account",
        sa.Column("escudos_racha", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "user_account", sa.Column("coins", sa.Integer(), nullable=False, server_default="0")
    )
    for tabla, columna in (
        ("day_close", "en_descanso"),
        ("day_close", "coins_otorgadas"),
        ("day_close", "escudo_usado"),
        ("user_account", "escudos_racha"),
        ("user_account", "coins"),
    ):
        op.alter_column(tabla, columna, server_default=None)
