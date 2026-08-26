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

# --- Coins (§2.5, opción A) ---
COINS_PERFECT_DAY: Final[int] = 10
COINS_LEVEL_UP: Final[int] = 50
COST_STREAK_SHIELD: Final[int] = 500

# --- Modo descanso (§2.6) ---
REST_DAYS_PER_YEAR: Final[int] = 7
REST_MODE_NOTICE_HOURS: Final[int] = 24
