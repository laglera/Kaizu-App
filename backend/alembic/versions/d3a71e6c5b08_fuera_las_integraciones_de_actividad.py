"""fuera las integraciones de actividad

Se retira Strava y con él la evidencia que aportaba un tercero. Caen las dos tablas y las
cuatro columnas de `habit` que decían con qué actividad se daba por cumplido.

La bajada recrea el esquema vacío. Los tokens de OAuth no vuelven —estaban cifrados con
una clave que esta migración también deja sin uso— así que quien quisiera Strava de nuevo
tendría que volver a conectarlo de todas formas.

Revision ID: d3a71e6c5b08
Revises: c2d5f18b03e4
Create Date: 2026-09-14 11:05:33.207841
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "d3a71e6c5b08"
down_revision: str | None = "c2d5f18b03e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("habit", "verificacion_minimo")
    op.drop_column("habit", "verificacion_metrica")
    op.drop_column("habit", "verificacion_deporte")
    op.drop_column("habit", "verificacion_fuente")
    op.drop_index(op.f("ix_external_activity_user_id"), table_name="external_activity")
    op.drop_index("ix_external_activity_user_fecha", table_name="external_activity")
    op.drop_index(op.f("ix_external_activity_fecha_local"), table_name="external_activity")
    op.drop_index(op.f("ix_external_activity_deporte"), table_name="external_activity")
    op.drop_table("external_activity")
    op.drop_index(op.f("ix_integration_account_user_id"), table_name="integration_account")
    op.drop_table("integration_account")


def downgrade() -> None:
    op.create_table(
        "integration_account",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("proveedor", sa.String(length=16), nullable=False),
        sa.Column("cuenta_externa_id", sa.String(length=64), nullable=False),
        sa.Column("access_token_cifrado", sa.String(length=512), nullable=False),
        sa.Column("refresh_token_cifrado", sa.String(length=512), nullable=False),
        sa.Column("expira_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scope", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
        sa.Column("estado", sa.String(length=16), nullable=False),
        sa.Column("conectada_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultima_sync_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sincronizado_hasta", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "proveedor", name="uq_integration_user_proveedor"),
    )
    op.create_index(
        op.f("ix_integration_account_user_id"), "integration_account", ["user_id"], unique=False
    )
    op.create_table(
        "external_activity",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("proveedor", sa.String(length=16), nullable=False),
        sa.Column("externa_id", sa.String(length=64), nullable=False),
        sa.Column("nombre", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("deporte", sa.String(length=40), nullable=False),
        sa.Column("comienzo", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fecha_local", sa.Date(), nullable=False),
        sa.Column("duracion_segundos", sa.Integer(), nullable=False),
        sa.Column("distancia_metros", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("habit_log_id", sa.Integer(), nullable=True),
        sa.Column("importada_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["habit_log_id"], ["habit_log.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "proveedor", "externa_id", name="uq_external_activity_proveedor_externa"
        ),
    )
    op.create_index(
        op.f("ix_external_activity_deporte"), "external_activity", ["deporte"], unique=False
    )
    op.create_index(
        op.f("ix_external_activity_fecha_local"), "external_activity", ["fecha_local"], unique=False
    )
    op.create_index(
        "ix_external_activity_user_fecha",
        "external_activity",
        ["user_id", "fecha_local"],
        unique=False,
    )
    op.create_index(
        op.f("ix_external_activity_user_id"), "external_activity", ["user_id"], unique=False
    )
    op.add_column("habit", sa.Column("verificacion_fuente", sa.String(length=16), nullable=True))
    op.add_column(
        "habit",
        sa.Column(
            "verificacion_deporte", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True
        ),
    )
    op.add_column("habit", sa.Column("verificacion_metrica", sa.String(length=16), nullable=True))
    op.add_column(
        "habit", sa.Column("verificacion_minimo", sa.Numeric(precision=10, scale=2), nullable=True)
    )
