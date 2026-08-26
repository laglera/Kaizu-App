"""Registro de ejecuciones del worker.

Existe desde la Fase 0 porque el cierre de día debe ser idempotente (DECISIONS.md §3):
la clave única `(job_name, run_key)` es lo que impide aplicar daño dos veces cuando el
worker reprocesa un backlog. En Fase 0 la usa el job de prueba; en Fase 2 la usará el
cierre de día con `run_key = f"{user_id}:{fecha_local}"`.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column, DateTime, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

# JSONB en Postgres; JSON genérico en SQLite, donde corre la suite de tests.
_JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")
# Todo instante se guarda tz-aware: en un producto cuyo día depende de la zona horaria
# del usuario, un `timestamp without time zone` es una ambigüedad esperando a ocurrir.
_TS = DateTime(timezone=True)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class SchedulerRun(SQLModel, table=True):
    __tablename__ = "scheduler_run"
    __table_args__ = (UniqueConstraint("job_name", "run_key", name="uq_scheduler_run_job_key"),)

    id: int | None = Field(default=None, primary_key=True)
    job_name: str = Field(max_length=64, index=True)
    run_key: str = Field(
        max_length=128, description="Clave de idempotencia, ej. 'user:fecha_local'"
    )
    started_at: datetime = Field(default_factory=_utcnow, sa_column=Column(_TS, nullable=False))
    finished_at: datetime | None = Field(default=None, sa_column=Column(_TS, nullable=True))
    ok: bool = True
    detail: dict[str, Any] | None = Field(
        default=None, sa_column=Column(_JSON_VARIANT, nullable=True)
    )
