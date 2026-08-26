"""Punto único de importación de modelos.

Alembic autogenera comparando contra `SQLModel.metadata`; cualquier modelo que no
se importe aquí es invisible para las migraciones. Al añadir un modelo nuevo,
añádelo también a este módulo.
"""

from sqlmodel import SQLModel  # noqa: F401

from app.models.scheduler_run import SchedulerRun  # noqa: F401

__all__ = ["SQLModel", "SchedulerRun"]
