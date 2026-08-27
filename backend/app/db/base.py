"""Punto único de importación de modelos para Alembic.

Alembic autogenera comparando contra `SQLModel.metadata`: un modelo que nadie importa es
invisible y su tabla no llega nunca a una migración. `app.models` es quien los reúne, así
que basta con importarlo entero.
"""

from sqlmodel import SQLModel

import app.models  # noqa: F401 — registra todos los modelos en SQLModel.metadata

__all__ = ["SQLModel"]
