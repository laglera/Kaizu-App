"""fuera el juego

Se retira todo lo que hacía de Kaizu un juego (ADR-046): la vida y el bloqueo a 0, el XP
y los niveles con sus ligas, las rachas, las temporadas, los retos, las insignias y la
dificultad con sus propuestas de ajuste. El cierre de día se queda, pero solo anota
cuántos hábitos tocaban y cuántos se cumplieron.

Los avisos de tipos que ya no existen se borran: el enum los rechazaría al leerlos, y
hablan de una vida o un nivel que ya no está en ninguna parte.

El `downgrade` recrea tablas y columnas, pero no los datos: lo que se borra aquí no vuelve.

Revision ID: c6f19a7d2e48
Revises: b81e4f2c9a30
Create Date: 2026-10-03 18:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

# `alembic/` es un directorio del proyecto, así que ruff trata este import como propio
# y lo coloca en su propio bloque. El hook `ruff_fix` de alembic.ini lo mantiene así.
from alembic import op

revision: str = "c6f19a7d2e48"
down_revision: str | None = "b81e4f2c9a30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AVISOS_RETIRADOS = (
    "nivel_subido",
    "hp_bajo",
    "cuenta_bloqueada",
    "cuenta_desbloqueada",
    "racha_rota",
    "temporada_cerrada",
    "reto_aceptado",
    "reto_terminado",
    "logro_desbloqueado",
    "ajuste_sugerido",
)

COLUMNAS_USUARIO = (
    "nivel",
    "xp_total",
    "hp_actual",
    "hp_max",
    "racha_actual",
    "racha_maxima",
    "estado_cuenta",
    "bloqueada_desde",
)

COLUMNAS_CIERRE = (
    "hp_antes",
    "hp_despues",
    "delta_hp",
    "racha_antes",
    "racha_resultante",
    "xp_bonus",
)


def upgrade() -> None:
    notificacion = sa.table("notification", sa.column("tipo", sa.String))
    op.execute(notificacion.delete().where(notificacion.c.tipo.in_(AVISOS_RETIRADOS)))

    op.drop_table("user_achievement")
    op.drop_table("challenge")
    op.drop_table("season_entry")
    op.drop_table("season")
    op.drop_table("habit_suggestion")

    op.drop_index(op.f("ix_user_account_estado_cuenta"), table_name="user_account")
    for columna in COLUMNAS_USUARIO:
        op.drop_column("user_account", columna)
    for columna in COLUMNAS_CIERRE:
        op.drop_column("day_close", columna)
    op.drop_column("habit_log", "xp_otorgado")
    op.drop_column("habit", "dificultad")
    op.drop_column("habit_template", "dificultad")


def downgrade() -> None:
    # Las columnas vuelven con un valor por defecto en el servidor: son NOT NULL y las
    # filas que ya existen necesitan uno. El que tenía una cuenta recién creada.
    op.add_column(
        "habit_template",
        sa.Column("dificultad", sa.String(length=16), nullable=False, server_default="medio"),
    )
    op.add_column(
        "habit",
        sa.Column("dificultad", sa.String(length=16), nullable=False, server_default="medio"),
    )
    op.add_column(
        "habit_log", sa.Column("xp_otorgado", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "day_close",
        sa.Column(
            "hp_antes", sa.Numeric(precision=6, scale=2), nullable=False, server_default="100"
        ),
    )
    op.add_column(
        "day_close",
        sa.Column(
            "hp_despues", sa.Numeric(precision=6, scale=2), nullable=False, server_default="100"
        ),
    )
    op.add_column(
        "day_close",
        sa.Column("delta_hp", sa.Numeric(precision=6, scale=2), nullable=False, server_default="0"),
    )
    for columna in ("racha_antes", "racha_resultante", "xp_bonus"):
        op.add_column(
            "day_close", sa.Column(columna, sa.Integer(), nullable=False, server_default="0")
        )

    op.add_column(
        "user_account", sa.Column("nivel", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column(
        "user_account", sa.Column("xp_total", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "user_account",
        sa.Column(
            "hp_actual", sa.Numeric(precision=6, scale=2), nullable=False, server_default="100"
        ),
    )
    op.add_column(
        "user_account", sa.Column("hp_max", sa.Integer(), nullable=False, server_default="100")
    )
    for columna in ("racha_actual", "racha_maxima"):
        op.add_column(
            "user_account", sa.Column(columna, sa.Integer(), nullable=False, server_default="0")
        )
    op.add_column(
        "user_account",
        sa.Column("estado_cuenta", sa.String(length=16), nullable=False, server_default="activa"),
    )
    op.add_column(
        "user_account",
        sa.Column("bloqueada_desde", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_user_account_estado_cuenta"), "user_account", ["estado_cuenta"], unique=False
    )

    op.create_table(
        "habit_suggestion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("habit_id", sa.Integer(), nullable=False),
        sa.Column("sentido", sa.String(length=16), nullable=False),
        sa.Column("motivo", sa.String(length=24), nullable=False),
        sa.Column("dificultad_actual", sa.String(length=16), nullable=False),
        sa.Column("dificultad_nueva", sa.String(length=16), nullable=True),
        sa.Column("meta_actual", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("meta_nueva", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("ratio_porcentaje", sa.Integer(), nullable=False),
        sa.Column("dias_observados", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=16), nullable=False),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resuelta_en", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["habit_id"], ["habit.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_habit_suggestion_habit_id"), "habit_suggestion", ["habit_id"], unique=False
    )
    op.create_index(
        "ix_habit_suggestion_user_estado", "habit_suggestion", ["user_id", "estado"], unique=False
    )
    op.create_index(
        op.f("ix_habit_suggestion_user_id"), "habit_suggestion", ["user_id"], unique=False
    )

    op.create_table(
        "season",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("inicio", sa.Date(), nullable=False),
        sa.Column("fin", sa.Date(), nullable=False),
        sa.Column("cerrada_en", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("numero", name="uq_season_numero"),
    )
    op.create_index(op.f("ix_season_inicio"), "season", ["inicio"], unique=False)
    op.create_index(op.f("ix_season_numero"), "season", ["numero"], unique=False)
    op.create_table(
        "season_entry",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("division", sa.String(length=16), nullable=False),
        sa.Column("xp_final", sa.Integer(), nullable=False),
        sa.Column("posicion", sa.Integer(), nullable=True),
        sa.Column("movimiento", sa.String(length=16), nullable=True),
        sa.Column("creada_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["season_id"], ["season.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("season_id", "user_id", name="uq_season_entry_season_user"),
    )
    op.create_index(
        "ix_season_entry_season_division", "season_entry", ["season_id", "division"], unique=False
    )
    op.create_index(op.f("ix_season_entry_season_id"), "season_entry", ["season_id"], unique=False)
    op.create_index(op.f("ix_season_entry_user_id"), "season_entry", ["user_id"], unique=False)

    op.create_table(
        "challenge",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("retador_id", sa.Integer(), nullable=False),
        sa.Column("retado_id", sa.Integer(), nullable=True),
        sa.Column("habito_retador_id", sa.Integer(), nullable=False),
        sa.Column("habito_retado_id", sa.Integer(), nullable=True),
        sa.Column("titulo", sa.String(length=60), nullable=False),
        sa.Column("dias", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=16), nullable=False),
        sa.Column("codigo_hash", sa.String(length=64), nullable=False),
        sa.Column("inicio", sa.Date(), nullable=True),
        sa.Column("fin", sa.Date(), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("aceptado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cerrado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ganador_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("dias >= 1", name="ck_challenge_dias"),
        sa.CheckConstraint("retador_id <> retado_id", name="ck_challenge_distintos"),
        sa.ForeignKeyConstraint(["ganador_id"], ["user_account.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["habito_retado_id"], ["habit.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["habito_retador_id"], ["habit.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["retado_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["retador_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_challenge_codigo_hash"), "challenge", ["codigo_hash"], unique=True)
    op.create_index(
        op.f("ix_challenge_habito_retador_id"), "challenge", ["habito_retador_id"], unique=False
    )
    op.create_index(
        "ix_challenge_retado_estado", "challenge", ["retado_id", "estado"], unique=False
    )
    op.create_index(op.f("ix_challenge_retado_id"), "challenge", ["retado_id"], unique=False)
    op.create_index(
        "ix_challenge_retador_estado", "challenge", ["retador_id", "estado"], unique=False
    )
    op.create_index(op.f("ix_challenge_retador_id"), "challenge", ["retador_id"], unique=False)

    op.create_table(
        "user_achievement",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("desbloqueado_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "slug", name="uq_user_achievement_user_slug"),
    )
    op.create_index(
        op.f("ix_user_achievement_user_id"), "user_achievement", ["user_id"], unique=False
    )
