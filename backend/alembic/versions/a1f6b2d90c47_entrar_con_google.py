"""entrar con google

Revision ID: a1f6b2d90c47
Revises: 31be4a308cd3
Create Date: 2026-09-05 10:12:41.008217
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "a1f6b2d90c47"
down_revision: str | None = "31be4a308cd3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable y sin `server_default`: las cuentas que ya existen no tienen Google
    # vinculado, y ese es exactamente el valor que les corresponde. El índice único es lo
    # que impide que dos cuentas de Kaizu reclamen la misma cuenta de Google.
    op.add_column("user_account", sa.Column("google_sub", sa.String(length=64), nullable=True))
    op.create_index(op.f("ix_user_account_google_sub"), "user_account", ["google_sub"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_user_account_google_sub"), table_name="user_account")
    op.drop_column("user_account", "google_sub")
