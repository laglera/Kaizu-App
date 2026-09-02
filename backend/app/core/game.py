"""Constantes de balance del juego (DECISIONS.md §2).

Se centralizan aquí, y no repartidas por los servicios, para poder recalibrarlas
sin tocar lógica. Ninguna de estas cifras debe aparecer literal en otro módulo.
"""

from decimal import Decimal
from typing import Final

# --- HP (§2.1) ---
HP_MAX: Final[int] = 100
DAMAGE_FULL_FAIL_DAY: Final[Decimal] = Decimal(20)  # día 100% fallado
HEAL_FULL_SUCCESS_DAY: Final[Decimal] = Decimal(10)  # día 100% cumplido
HP_ON_UNBLOCK: Final[int] = 30  # HP devuelto tras un día perfecto estando bloqueado

# --- XP y niveles (§2.2) ---
XP_PER_HABIT: Final[int] = 10
XP_PERFECT_DAY_BONUS: Final[int] = 20
XP_LEVEL_BASE: Final[int] = 50
XP_LEVEL_STEP: Final[int] = 20  # XP(nivel -> nivel+1) = 50 + 20 * nivel
MAX_LEVEL: Final[int] = 50

DIFFICULTY_MULTIPLIERS: Final[dict[str, Decimal]] = {
    "facil": Decimal("1.0"),
    "medio": Decimal("1.5"),
    "dificil": Decimal("2.0"),
}

STREAK_BONUS_PER_WEEK: Final[Decimal] = Decimal("0.10")  # +10% por cada 7 días
STREAK_BONUS_CAP: Final[Decimal] = Decimal("0.50")

# Ligas por nivel (§2.2)
LEAGUES: Final[tuple[tuple[str, int, int], ...]] = (
    ("Bronce", 1, 10),
    ("Plata", 11, 20),
    ("Oro", 21, 30),
    ("Platino", 31, 40),
    ("Diamante", 41, 50),
)

# --- Hábitos activos (§2.4) ---
MIN_ACTIVE_HABITS: Final[int] = 3
MAX_ACTIVE_HABITS: Final[int] = 5
HABIT_CHANGE_COOLDOWN_DAYS: Final[int] = 7

# --- Clanes (Fase 3, PROJECT.md §7) ---
# 3-6 personas. El mínimo no se impone al crear —un clan nace con una— sino que marca
# cuándo el grupo tiene masa crítica para que la validación por pares funcione: con dos
# miembros, el jurado es una sola persona y deja de ser un jurado.
CLAN_MIN_MIEMBROS: Final[int] = 3
CLAN_MAX_MIEMBROS: Final[int] = 6

# --- Validación por pares (Fase 3, PROJECT.md §7 tarea 2) ---
# Cuántos votos coincidentes deciden una evidencia. Dos y no uno: con un solo voto, el
# veredicto depende de quién abra la app primero, y una persona sola decidiendo sobre la
# evidencia de otra es exactamente la dinámica que el jurado quiere evitar.
JURY_VOTES_TO_DECIDE: Final[int] = 2
# Qué pasa con la evidencia que nadie mira. Se aprueba sola a las 48 horas: dejarla en el
# limbo castigaría al autor por la inactividad de sus compañeros, que es lo único del
# sistema sobre lo que no tiene ningún control.
JURY_AUTO_APPROVE_HOURS: Final[int] = 48

# --- Coins (§2.5, opción A) ---
COINS_PERFECT_DAY: Final[int] = 10
COINS_LEVEL_UP: Final[int] = 50
COST_STREAK_SHIELD: Final[int] = 500

# --- Ligas por temporada (Fase 3, PROJECT.md §7 tarea 3) ---
# Una semana. Más corta y la clasificación premia el pico de un día; más larga y quien
# empieza mal ya no puede remontar, que es cuando la gente deja de mirarla.
SEASON_DAYS: Final[int] = 7
# Cuánta gente sube y baja de división al cerrar. Asimétrico a propósito: subir tiene que
# ser más probable que bajar, porque la caída se siente el triple que el ascenso.
SEASON_PROMOTED_RATIO: Final[float] = 0.30
SEASON_RELEGATED_RATIO: Final[float] = 0.20
# Nadie sube con la temporada en blanco: sin esto, en una división de tres personas
# inactivas ascendería quien no hizo nada, y el ascenso dejaría de significar algo.
SEASON_MIN_XP_TO_PROMOTE: Final[int] = 1

# --- Retos (Fase 3, PROJECT.md §7 tarea 4) ---
# Entre tres días y un mes. Menos de tres no es un reto y más de treinta deja de ser un
# compromiso con fecha de fin, que es justo lo que lo hace aceptable.
CHALLENGE_MIN_DAYS: Final[int] = 3
CHALLENGE_MAX_DAYS: Final[int] = 30
CHALLENGE_INVITE_TTL_HOURS: Final[int] = 72
# Cuántos retos activos a la vez. Uno: el reto compite por la misma atención que los
# hábitos, y tres retos simultáneos son cinco hábitos disfrazados de competición.
CHALLENGE_MAX_ACTIVOS: Final[int] = 1

# --- Tablón del clan (Fase 3, PROJECT.md §7 tarea 8) ---
# Un mensaje corto: es un tablón para avisar de algo, no una mensajería. El límite marca
# la diferencia mejor que cualquier explicación en la interfaz.
CLAN_MESSAGE_MAX_CHARS: Final[int] = 500
# Cuántos mensajes se pueden mandar por hora y persona. Freno anti-inundación: seis
# personas y ningún límite bastan para que el tablón deje de leerse.
CLAN_MESSAGES_PER_HOUR: Final[int] = 20

# --- Modo descanso (§2.6) ---
REST_DAYS_PER_YEAR: Final[int] = 7
REST_MODE_NOTICE_HOURS: Final[int] = 24

# --- Cierre de día (§2.1, §2.3) ---
# Cuántos días de retraso recupera el worker como máximo en una sola pasada. Más allá de
# esa ventana los días se cierran sin efecto: quien lleva un mes sin aparecer ya está
# bloqueado desde el quinto día (HP llega a 0 con −20/día), así que seguir restando no
# cambia su estado y sí obliga al worker a recorrer cientos de días por usuario.
MAX_DAY_CLOSE_BACKLOG_DAYS: Final[int] = 30

# Umbral de aviso de HP bajo: por debajo de esto se notifica al usuario.
HP_LOW_THRESHOLD: Final[int] = 30

# --- Detección de evidencia reutilizada (DECISIONS.md §4.4) ---
# Distancia de Hamming máxima entre dos pHash para considerarlos la misma imagen. 64 bits
# de hash: 0 es idéntica, ≤10 tolera recortes y recompresiones sin marcar fotos distintas.
PHASH_DUPLICATE_DISTANCE: Final[int] = 10

# --- Dificultad adaptativa (Fase 4, PROJECT.md §7 tarea 1) ---
# Cuántos días se miran para opinar sobre un hábito. Tres semanas: menos y una racha de
# gripe decide, más y el sistema tarda un mes en reaccionar a alguien que ya se aburre.
ADAPTIVE_WINDOW_DAYS: Final[int] = 21
# Cuántos de esos días tienen que haber estado programados para que la cifra signifique
# algo. Con menos de diez observaciones, el porcentaje de cumplimiento es ruido.
ADAPTIVE_MIN_OBSERVACIONES: Final[int] = 10
# Por encima de este cumplimiento se propone subir el listón; por debajo del otro, bajarlo.
# Entre los dos no se propone nada: esa franja es exactamente donde el hábito está bien
# calibrado, y el silencio del sistema es la respuesta correcta.
ADAPTIVE_RAISE_RATIO: Final[float] = 0.90
ADAPTIVE_LOWER_RATIO: Final[float] = 0.40
# Cuánto se mueve la meta de la métrica en cada ajuste. Un 15% es un salto que se nota
# sin ser el que hace abandonar: de 30 a 35 minutos, no de 30 a 60.
ADAPTIVE_METRIC_STEP: Final[Decimal] = Decimal("0.15")
# Cuánto espera el sistema antes de volver a opinar sobre el mismo hábito, se acepte la
# propuesta o se descarte. Coincide con la ventana: proponer otra vez antes de tener una
# ventana entera de datos nuevos sería opinar dos veces sobre los mismos días.
ADAPTIVE_COOLDOWN_DAYS: Final[int] = 21

# --- Propuestas de la comunidad (Fase 4, PROJECT.md §7 tarea 5) ---
# Cuántos apoyos hacen que una propuesta se destaque en la cola de revisión. No la
# aprueban: aprobar es una decisión humana, y un umbral automático convertiría el catálogo
# en algo que un grupo coordinado puede llenar (ADR-027).
PROPOSAL_VOTOS_DESTACADA: Final[int] = 10

# --- Modo sin evidencia (Fase 4, PROJECT.md §7 tarea 6) ---
# Cuántos hábitos activos pueden marcarse sin demostrar nada. Uno: con tres a cinco
# activos, uno es la válvula para lo que no se puede fotografiar sin teatro; dos ya
# convierte el producto en una lista de tareas (ADR-028).
MAX_ACTIVE_SIN_EVIDENCIA: Final[int] = 1
# Cuánto XP da un hábito marcado sin prueba, en proporción al mismo hábito demostrado. La
# mitad: lo que se recompensa es la evidencia, no la casilla, y una diferencia menor no se
# nota lo suficiente como para que la elección signifique algo.
XP_RATIO_SIN_EVIDENCIA: Final[Decimal] = Decimal("0.5")
