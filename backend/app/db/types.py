"""Tipos de columna compartidos por los modelos.

Centralizados para que la regla no dependa de que quien escriba el siguiente modelo se
acuerde: todo instante es `timestamptz` (ADR-005) y el JSON usa JSONB solo en Postgres,
porque la suite de tests corre sobre SQLite (ADR-008).
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, DateTime, String, TypeDecorator
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect


class UTCDateTime(TypeDecorator):
    """`timestamptz` que además garantiza que lo que sale de la base de datos es aware.

    La columna es `DateTime(timezone=True)` en los dos motores, pero SQLite —donde corre
    la suite (ADR-008)— no guarda el offset y devuelve datetimes *naive*. Compararlos con
    `datetime.now(UTC)` lanza `TypeError`, y ese fallo aparecería solo en los tests, no en
    producción: exactamente el tipo de divergencia que hace que una suite deje de decir
    algo sobre el sistema real.

    Escribir un instante sin zona horaria se rechaza en lugar de asumirle una. En un
    producto cuyo día depende de la zona del usuario, adivinar es cómo se cuela un error
    de varias horas que nadie ve hasta que un día se anota en la fecha equivocada.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Los instantes se guardan con zona horaria; este viene sin ella")
        return value.astimezone(UTC)

    def process_result_value(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


TZDateTime = UTCDateTime()

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


class StrEnumType(TypeDecorator):
    """Guarda un `StrEnum` como texto, no como el tipo ENUM nativo de Postgres.

    Con un ENUM nativo, añadir una categoría de hábito —cosa que la Fase 4 prevé
    explícitamente, con la comunidad proponiendo plantillas— es un `ALTER TYPE ... ADD
    VALUE`, que Postgres no deja revertir: para quitar un valor hay que recrear el tipo y
    reescribir todas las columnas que lo usan. En texto, el catálogo de valores lo
    gobierna la aplicación y la migración es un no-op.

    A cambio de eso, el decorador devuelve el miembro del enum al leer, de modo que el
    código sigue comparando `log.estado is LogStatus.APROBADO` y no cadenas sueltas.
    """

    impl = String
    cache_ok = True

    def __init__(self, enum_cls: type[StrEnum], length: int = 32) -> None:
        self.enum_cls = enum_cls
        super().__init__(length=length)

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return str(value.value) if isinstance(value, StrEnum) else str(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> StrEnum | None:
        return None if value is None else self.enum_cls(value)
