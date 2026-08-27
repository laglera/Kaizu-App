"""Enumeraciones compartidas por modelos y schemas.

Se guardan en base de datos como texto (no como el tipo ENUM de Postgres): añadir un
valor nuevo a un ENUM nativo es una migración con `ALTER TYPE` que no se puede revertir
sin recrear el tipo, y este catálogo va a crecer (categorías nuevas en Fase 4).
"""

from enum import StrEnum


class AccountStatus(StrEnum):
    ACTIVA = "activa"
    BLOQUEADA = "bloqueada"


class EvidenceType(StrEnum):
    """Cómo se demuestra un hábito (PROJECT.md §5).

    `CHECKBOX` existe porque el modelo lo contempla, pero contradice el principio de
    "evidencia sobre intención": no se ofrece en el catálogo y solo es elegible en
    hábitos custom.
    """

    FOTO = "foto"
    VIDEO = "video"
    TEXTO = "texto"
    CHECKBOX = "checkbox"


class Difficulty(StrEnum):
    """Multiplicador de XP. Las claves coinciden con `game.DIFFICULTY_MULTIPLIERS`."""

    FACIL = "facil"
    MEDIO = "medio"
    DIFICIL = "dificil"


class Frequency(StrEnum):
    DIARIO = "diario"
    SEMANAL = "semanal"
    PERSONALIZADO = "personalizado"


class HabitCategory(StrEnum):
    SALUD = "salud"
    EJERCICIO = "ejercicio"
    ALIMENTACION = "alimentacion"
    SUENO = "sueno"
    LECTURA = "lectura"
    APRENDIZAJE = "aprendizaje"
    SOCIAL = "social"
    PANTALLA = "pantalla"
    META_PERSONAL = "meta_personal"


class TokenPurpose(StrEnum):
    VERIFICAR_EMAIL = "verificar_email"
    RESET_PASSWORD = "reset_password"
