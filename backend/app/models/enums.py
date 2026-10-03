"""Enumeraciones compartidas por modelos y schemas.

Se guardan en base de datos como texto (no como el tipo ENUM de Postgres): añadir un
valor nuevo a un ENUM nativo es una migración con `ALTER TYPE` que no se puede revertir
sin recrear el tipo, y este catálogo va a crecer (categorías nuevas en Fase 4).
"""

from enum import StrEnum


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


class LogStatus(StrEnum):
    """Estado de una evidencia.

    En el MVP la evidencia se autoaprueba (`APROBADO` en el momento de subirla), pero el
    catálogo contempla ya los otros dos: la moderación automática de la subida puede
    dejarla `EN_REVISION`, y un administrador puede rechazarla después. Sin estos estados
    desde el día uno, retirar una evidencia falsa no tendría dónde quedar escrito.
    """

    APROBADO = "aprobado"
    EN_REVISION = "en_revision"
    RECHAZADO = "rechazado"


class ModerationFlag(StrEnum):
    """Por qué una evidencia acabó en la cola de revisión."""

    NINGUNA = "ninguna"
    DUPLICADA = "duplicada"  # el pHash coincide con otra evidencia previa
    CONTENIDO = "contenido"  # el clasificador la marcó como posible contenido explícito
    REPORTADA = "reportada"  # otra persona la reportó
    # Fase 4: un modelo de visión no la ve coherente con el criterio del hábito. Es la
    # sospecha más débil de todas y por eso nunca decide sola (ADR-026).
    IMPLAUSIBLE = "implausible"


class VeredictoIA(StrEnum):
    """Lo que opina el verificador de plausibilidad sobre una foto (Fase 4).

    `NO_EVALUADA` es el estado normal, no un error: cubre la evidencia de quien no ha dado
    su consentimiento, la que aún no ha pasado por el worker y la que el proveedor no pudo
    juzgar. Distinguirla de `PLAUSIBLE` importa: "nadie la ha mirado" y "la miró y le
    pareció bien" son cosas distintas para el moderador que llega después.
    """

    NO_EVALUADA = "no_evaluada"
    PLAUSIBLE = "plausible"
    DUDOSA = "dudosa"


class ReportReason(StrEnum):
    CONTENIDO_INAPROPIADO = "contenido_inapropiado"
    NO_DEMUESTRA_HABITO = "no_demuestra_habito"
    REUTILIZADA = "reutilizada"
    OTRO = "otro"


class ReportStatus(StrEnum):
    ABIERTO = "abierto"
    RESUELTO_VALIDA = "resuelto_valida"
    RESUELTO_RETIRADA = "resuelto_retirada"


class BuddyStatus(StrEnum):
    PENDIENTE = "pendiente"
    ACEPTADA = "aceptada"
    TERMINADA = "terminada"


class ClanRole(StrEnum):
    """Quién manda dentro de un clan.

    Dos roles y no una tabla de permisos: las únicas capacidades que el líder tiene de más
    son rotar el enlace, expulsar y disolver. Un sistema de permisos con tres permisos es
    andamiaje, igual que lo sería para `es_admin`.
    """

    LIDER = "lider"
    MIEMBRO = "miembro"


class NotificationType(StrEnum):
    """Tipos de aviso in-app."""

    HABITO_PENDIENTE = "habito_pendiente"
    DIA_CERRADO = "dia_cerrado"
    EVIDENCIA_RECHAZADA = "evidencia_rechazada"
    BUDDY_INVITACION = "buddy_invitacion"
    BUDDY_ACEPTADO = "buddy_aceptado"
    BUDDY_DIA_COMPLETO = "buddy_dia_completo"
    # --- Clan (Fase 3) ---
    CLAN_MIEMBRO_NUEVO = "clan_miembro_nuevo"
    CLAN_MIEMBRO_SALIO = "clan_miembro_salio"
    CLAN_EXPULSADO = "clan_expulsado"
    CLAN_DISUELTO = "clan_disuelto"
    CLAN_LIDERAZGO = "clan_liderazgo"
    # --- Fase 4 ---
    HABITO_VERIFICADO = "habito_verificado"
