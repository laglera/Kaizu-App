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
    # Fase 4: la evidencia la aporta un tercero —una actividad de Strava—, no la persona.
    # No se elige al crear un hábito: aparece sola en el registro que genera una
    # integración, y es la única evidencia del sistema que su autor no puede fabricar.
    DISPOSITIVO = "dispositivo"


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


class SentidoAjuste(StrEnum):
    """Hacia dónde propone moverse una sugerencia de dificultad (Fase 4)."""

    SUBIR = "subir"
    BAJAR = "bajar"


class MotivoAjuste(StrEnum):
    """Por qué se propone el ajuste. El texto lo redacta el servicio; esto es el dato.

    Se guarda el motivo y no solo la frase porque la propuesta se conserva después de
    aceptarse o descartarse, y "cuántas veces se descarta una subida de meta" es
    exactamente la pregunta que decide si estos umbrales están bien puestos.
    """

    CUMPLIMIENTO_ALTO = "cumplimiento_alto"
    CUMPLIMIENTO_BAJO = "cumplimiento_bajo"


class EstadoPropuesta(StrEnum):
    """Una propuesta de hábito para el catálogo (Fase 4, tarea 5).

    No hay estado "candidata" por muchos votos que junte: los votos ordenan la cola de
    revisión, no deciden. Un umbral automático convertiría el catálogo en algo que se
    puede llenar con un grupo coordinado.
    """

    ABIERTA = "abierta"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"


class EstadoSugerencia(StrEnum):
    PENDIENTE = "pendiente"
    ACEPTADA = "aceptada"
    DESCARTADA = "descartada"


class IntegrationProvider(StrEnum):
    """Servicios de salud/deporte conectables (Fase 4, tarea 2).

    Solo Strava. Apple Health y Google Fit no tienen forma de leerse desde un servidor
    web, y el motivo está en ADR-024, no en este enum: aquí solo caben los que existen.
    """

    STRAVA = "strava"


class EstadoIntegracion(StrEnum):
    CONECTADA = "conectada"
    # El proveedor dejó de aceptar el token: caducó sin poder refrescarse, la persona
    # revocó el permiso desde su cuenta, o la clave de cifrado se rotó. Se distingue de
    # borrar la fila para poder decirle a alguien "vuelve a conectar Strava" en lugar de
    # que la conexión desaparezca sin explicación.
    CADUCADA = "caducada"


class MetricaExterna(StrEnum):
    """Qué se mira de una actividad importada para dar un hábito por cumplido."""

    DURACION = "duracion"  # minutos en movimiento
    DISTANCIA = "distancia"  # kilómetros


class PlanPremium(StrEnum):
    """Los dos plazos de la suscripción (Fase 5).

    Dos y no cuatro: mensual para probar y anual para quien ya sabe que se queda. Un plan
    trimestral o semestral no cambia la decisión de nadie y multiplica los precios que hay
    que mantener en Stripe, en la interfaz y en los tests.
    """

    MENSUAL = "mensual"
    ANUAL = "anual"


class EstadoSuscripcion(StrEnum):
    """En qué punto está la suscripción de alguien.

    `IMPAGADA` no es lo mismo que `CANCELADA` y por eso existe: cuando el cobro de la
    renovación falla, Stripe reintenta durante días. Apagar premium en el primer intento
    fallido castigaría una tarjeta caducada como si fuera una baja, así que el estado se
    distingue y el acceso se conserva hasta `periodo_fin`.
    """

    ACTIVA = "activa"
    IMPAGADA = "impagada"
    CANCELADA = "cancelada"


class TemaInterfaz(StrEnum):
    """El color de la interfaz (Fase 5, beneficio premium).

    Solo el color de marca cambia: los semánticos del juego —HP, XP, racha— son los
    mismos en los cuatro temas. Si el naranja de la racha pudiera ser otro, el HUD dejaría
    de leerse de un vistazo, que es lo único que se le pide.
    """

    KAIZU = "kaizu"
    INDIGO = "indigo"
    CIRUELA = "ciruela"
    PIZARRA = "pizarra"


class TokenPurpose(StrEnum):
    VERIFICAR_EMAIL = "verificar_email"
    RESET_PASSWORD = "reset_password"


class LogStatus(StrEnum):
    """Estado de una evidencia.

    En el MVP la evidencia se autoaprueba (`APROBADO` en el momento de subirla), pero el
    catálogo contempla ya los otros dos: la moderación automática de la subida puede
    dejarla `EN_REVISION`, y un administrador puede rechazarla después. Sin estos estados
    desde el día uno, el XP otorgado no tendría cómo revertirse.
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
    JURADO = "jurado"  # espera el voto del clan (Fase 3), no una sospecha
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


class VotoJurado(StrEnum):
    """El veredicto de un miembro del clan sobre la evidencia de otro."""

    VALIDA = "valida"
    NO_VALIDA = "no_valida"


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


class ChallengeStatus(StrEnum):
    PENDIENTE = "pendiente"
    ACTIVO = "activo"
    TERMINADO = "terminado"
    # Cancelado antes de empezar o abandonado por alguien: son el mismo estado porque en
    # los dos casos el reto no llegó a tener un resultado que contar.
    CANCELADO = "cancelado"


class Division(StrEnum):
    """Las divisiones de la competición semanal, de menor a mayor.

    Comparten nombre con los rangos por nivel de `game.LEAGUES` porque el vocabulario del
    género es ese, pero son cosas distintas: el rango dice cuánto has jugado en total y la
    división, cómo te fue la semana pasada. La interfaz los llama "rango" y "división"
    justo para que no se confundan.
    """

    BRONCE = "bronce"
    PLATA = "plata"
    ORO = "oro"
    PLATINO = "platino"
    DIAMANTE = "diamante"


class MovimientoDivision(StrEnum):
    SUBE = "sube"
    SIGUE = "sigue"
    BAJA = "baja"


class NotificationType(StrEnum):
    """Tipos de aviso in-app."""

    HABITO_PENDIENTE = "habito_pendiente"
    DIA_CERRADO = "dia_cerrado"
    NIVEL_SUBIDO = "nivel_subido"
    HP_BAJO = "hp_bajo"
    CUENTA_BLOQUEADA = "cuenta_bloqueada"
    CUENTA_DESBLOQUEADA = "cuenta_desbloqueada"
    RACHA_ROTA = "racha_rota"
    ESCUDO_USADO = "escudo_usado"
    EVIDENCIA_RECHAZADA = "evidencia_rechazada"
    BUDDY_INVITACION = "buddy_invitacion"
    BUDDY_ACEPTADO = "buddy_aceptado"
    BUDDY_DIA_COMPLETO = "buddy_dia_completo"
    BUDDY_REACCION = "buddy_reaccion"
    # --- Clan (Fase 3) ---
    CLAN_MIEMBRO_NUEVO = "clan_miembro_nuevo"
    CLAN_MIEMBRO_SALIO = "clan_miembro_salio"
    CLAN_EXPULSADO = "clan_expulsado"
    CLAN_DISUELTO = "clan_disuelto"
    CLAN_LIDERAZGO = "clan_liderazgo"
    JURADO_PENDIENTE = "jurado_pendiente"
    JURADO_VALIDADA = "jurado_validada"
    TEMPORADA_CERRADA = "temporada_cerrada"
    RETO_ACEPTADO = "reto_aceptado"
    RETO_TERMINADO = "reto_terminado"
    LOGRO_DESBLOQUEADO = "logro_desbloqueado"
    # --- Fase 4 ---
    AJUSTE_SUGERIDO = "ajuste_sugerido"
    HABITO_VERIFICADO = "habito_verificado"
    PROPUESTA_RESUELTA = "propuesta_resuelta"
    INTEGRACION_CADUCADA = "integracion_caducada"
    # --- Fase 5 ---
    PREMIUM_ACTIVADO = "premium_activado"
    PREMIUM_TERMINADO = "premium_terminado"
    PAGO_FALLIDO = "pago_fallido"
