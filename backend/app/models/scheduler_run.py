"""Registro de ejecuciones del worker.

Existe desde la Fase 0 porque el cierre de día debe ser idempotente (DECISIONS.md §3):
la clave única `(job_name, run_key)` es lo que impide aplicar daño dos veces cuando el
worker reprocesa un backlog. En Fase 0 la usa el job de prueba; en Fase 2 la usará el
cierre de día con `run_key = f"{user_id}:{fecha_local}"`.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import JSONVariant, TZDateTime, utcnow


class SchedulerRun(SQLModel, table=True):
    __tablename__ = "scheduler_run"
    __table_args__ = (UniqueConstraint("job_name", "run_key", name="uq_scheduler_run_job_key"),)

    id: int | None = Field(default=None, primary_key=True)
    job_name: str = Field(max_length=64, index=True)
    run_key: str = Field(
        max_length=128, description="Clave de idempotencia, ej. 'user:fecha_local'"
    )
    started_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    finished_at: datetime | None = Field(default=None, sa_column=Column(TZDateTime, nullable=True))
    ok: bool = True
    detail: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSONVariant, nullable=True)
    )
