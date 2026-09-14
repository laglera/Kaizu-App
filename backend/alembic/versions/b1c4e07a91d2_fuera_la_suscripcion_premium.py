"""fuera la suscripcion premium

Se retira la mitad de pago del producto: la suscripción, los avisos de la pasarela y el
tema de color que se compraba con ella. La bajada recrea el esquema, no los datos: lo que
había en `subscription` vivía en Stripe antes que aquí, y reconstruirlo desde esta base de
datos sería inventárselo.

Revision ID: b1c4e07a91d2
Revises: a1f6b2d90c47
Create Date: 2026-09-14 10:12:41.882013
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "b1c4e07a91d2"
down_revision: str | None = "a1f6b2d90c47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("user_account", "tema")
    op.drop_index(op.f("ix_billing_event_tipo"), table_name="billing_event")
    op.drop_index(op.f("ix_billing_event_evento_id"), table_name="billing_event")
    op.drop_table("billing_event")
    op.drop_index(op.f("ix_subscription_user_id"), table_name="subscription")
    op.drop_index(op.f("ix_subscription_stripe_customer_id"), table_name="subscription")
    op.drop_index(op.f("ix_subscription_periodo_fin"), table_name="subscription")
    op.drop_index(op.f("ix_subscription_estado"), table_name="subscription")
    op.drop_table("subscription")


def downgrade() -> None:
    op.create_table(
        "subscription",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("stripe_customer_id", sa.String(length=64), nullable=False),
        sa.Column("stripe_subscription_id", sa.String(length=64), nullable=True),
        sa.Column("plan", sa.String(length=16), nullable=True),
        sa.Column("estado", sa.String(length=16), nullable=False),
        sa.Column("periodo_fin", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelar_al_final", sa.Boolean(), nullable=False),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actualizada_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stripe_subscription_id"),
    )
    op.create_index(op.f("ix_subscription_estado"), "subscription", ["estado"], unique=False)
    op.create_index(
        op.f("ix_subscription_periodo_fin"), "subscription", ["periodo_fin"], unique=False
    )
    op.create_index(
        op.f("ix_subscription_stripe_customer_id"),
        "subscription",
        ["stripe_customer_id"],
        unique=False,
    )
    op.create_index(op.f("ix_subscription_user_id"), "subscription", ["user_id"], unique=True)
    op.create_table(
        "billing_event",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("evento_id", sa.String(length=64), nullable=False),
        sa.Column("tipo", sa.String(length=64), nullable=False),
        sa.Column("recibido_en", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_billing_event_evento_id"), "billing_event", ["evento_id"], unique=True)
    op.create_index(op.f("ix_billing_event_tipo"), "billing_event", ["tipo"], unique=False)
    # Mismo motivo que cuando se creó: la columna es NOT NULL y la tabla tiene filas, así
    # que estrena valor con `server_default` y se le retira después.
    op.add_column(
        "user_account",
        sa.Column("tema", sa.String(length=16), nullable=False, server_default="kaizu"),
    )
    op.alter_column("user_account", "tema", server_default=None)
