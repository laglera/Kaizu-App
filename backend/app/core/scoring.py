"""Aritmética del juego: HP, XP, niveles y racha (DECISIONS.md §2).

Todas las funciones de este módulo son puras: reciben números y devuelven números, sin
tocar la base de datos ni el reloj. Es deliberado. Esta es la lógica que decide cuánto
duele fallar y cuánto cuesta subir de nivel, es la que más caro sale equivocar, y es la
única que se puede probar exhaustivamente sin levantar nada (ADR-008).

Las constantes viven en `app.core.game`; aquí solo está cómo se combinan.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from app.core import game
from app.models.enums import Difficulty

# Dos decimales: es la precisión de la columna `HPNumeric`. Cuadrar el redondeo aquí y en
# la columna evita que el HP guardado y el calculado difieran en el segundo decimal.
_CENTESIMAS = Decimal("0.01")


def _redondear(valor: Decimal) -> Decimal:
    return valor.quantize(_CENTESIMAS, rounding=ROUND_HALF_UP)


# --- HP ---


def delta_hp(programados: int, cumplidos: int) -> Decimal:
    """Cuánto HP cambia un día con `cumplidos` de `programados` hábitos.

    El daño y la curación se normalizan por el número de hábitos *programados ese día*:
    cumplir el 100%% siempre suma 10 y fallarlo todo siempre resta 20, tengas 3 hábitos o
    5. Sin normalizar, el usuario aprende que tener menos hábitos es estrictamente mejor y
    el sistema empuja hacia el mínimo (DECISIONS.md §2.1).

    Un día sin hábitos programados es neutro: ni cura ni daña. No es un día cumplido —no
    se ha hecho nada— pero tampoco fallado, porque no había nada que fallar.
    """
    if programados <= 0:
        return Decimal(0)
    cumplidos = max(0, min(cumplidos, programados))
    fallados = programados - cumplidos
    bruto = (
        game.HEAL_FULL_SUCCESS_DAY * cumplidos - game.DAMAGE_FULL_FAIL_DAY * fallados
    ) / Decimal(programados)
    return _redondear(bruto)


def aplicar_hp(hp_actual: Decimal, delta: Decimal, hp_max: int) -> Decimal:
    """Suma el delta manteniendo el saldo dentro de [0, hp_max]."""
    return _redondear(max(Decimal(0), min(Decimal(hp_max), hp_actual + delta)))


def dia_cuenta_para_racha(programados: int, cumplidos: int) -> bool:
    """Un día cuenta para la racha si su delta de HP no es negativo (DECISIONS.md §2.3).

    Una sola regla gobierna HP y racha. El "mínimo de hábitos configurable" del PROJECT.md
    original se eliminó porque era el vector de explotación: mínimo en 1 y racha infinita
    mientras el HP se desangra.

    Un día sin nada programado tiene delta 0, pero no cuenta: la racha mide días
    cumplidos, y no hacer nada no es cumplir. Tampoco la rompe — de eso se encarga
    `resultado_racha`.
    """
    return programados > 0 and delta_hp(programados, cumplidos) >= 0


# --- XP y niveles ---


def xp_acumulado_para_nivel(nivel: int) -> int:
    """XP total necesario para *estar* en un nivel dado.

    `XP(n -> n+1) = 50 + 20n`, así que el acumulado hasta el nivel L es la suma
    telescópica `(L-1)(50 + 10L)`. Para L=50 son 26.950 XP, la cifra de DECISIONS.md §2.2.
    """
    if nivel <= 1:
        return 0
    return (nivel - 1) * (game.XP_LEVEL_BASE + 10 * nivel)


def nivel_para_xp(xp_total: int) -> int:
    """Nivel que corresponde a un XP acumulado, con tope en `MAX_LEVEL`.

    Se resuelve por búsqueda binaria y no iterando desde 1: son 50 niveles hoy, pero el
    coste de que esta función sea O(log n) es una línea y el de descubrir que era O(n) en
    producción, un incidente.
    """
    if xp_total <= 0:
        return 1
    bajo, alto = 1, game.MAX_LEVEL
    while bajo < alto:
        medio = (bajo + alto + 1) // 2
        if xp_acumulado_para_nivel(medio) <= xp_total:
            bajo = medio
        else:
            alto = medio - 1
    return bajo


def progreso_de_nivel(xp_total: int) -> tuple[int, int, int]:
    """`(nivel, xp dentro del nivel, xp que pide el nivel)`. Lo que dibuja la barra del HUD.

    En el nivel máximo el tramo es 0/0: no hay siguiente nivel al que progresar, y
    devolver un denominador falso haría que la barra se quedase congelada a media altura
    para siempre.
    """
    nivel = nivel_para_xp(xp_total)
    if nivel >= game.MAX_LEVEL:
        return nivel, 0, 0
    base = xp_acumulado_para_nivel(nivel)
    siguiente = xp_acumulado_para_nivel(nivel + 1)
    return nivel, xp_total - base, siguiente - base


def bonus_racha(racha_dias: int) -> Decimal:
    """+10% por cada 7 días consecutivos, tope +50% (DECISIONS.md §2.2)."""
    if racha_dias <= 0:
        return Decimal(0)
    semanas = racha_dias // 7
    return min(game.STREAK_BONUS_CAP, game.STREAK_BONUS_PER_WEEK * semanas)


def xp_por_habito(dificultad: Difficulty, racha_dias: int, sin_evidencia: bool = False) -> int:
    """XP de un hábito cumplido: base × dificultad × (1 + bonus de racha).

    Se calcula con la racha *vigente en el momento de registrar*, no con la que resulte
    del cierre de día. El usuario ve el XP en el instante en que sube la evidencia, y una
    cifra que cambia horas después, en un cálculo que no ha visto, se lee como un error.

    **Sin evidencia vale la mitad** (`XP_RATIO_SIN_EVIDENCIA`). No es un castigo, es la
    definición del producto puesta en una cifra: lo que se recompensa es demostrar el
    hábito, y una casilla marcada no lo demuestra. El HP y la racha no se tocan —fallar
    duele lo mismo se demuestre o no—, porque penalizar dos veces la misma elección
    convertiría la válvula en una trampa (ADR-028).
    """
    multiplicador = game.DIFFICULTY_MULTIPLIERS[str(dificultad)]
    bruto = Decimal(game.XP_PER_HABIT) * multiplicador * (Decimal(1) + bonus_racha(racha_dias))
    if sin_evidencia:
        bruto *= game.XP_RATIO_SIN_EVIDENCIA
    return int(bruto.quantize(Decimal(1), rounding=ROUND_HALF_UP))


# --- Racha ---


def resultado_racha(
    racha_actual: int, programados: int, cumplidos: int, escudos: int
) -> tuple[int, int, bool]:
    """Racha, escudos y si se ha consumido uno, tras cerrar un día.

    Tres desenlaces:

    - **día cumplido** (delta de HP no negativo): la racha sube;
    - **día sin hábitos programados**: la racha se mantiene. Ni premia ni castiga: el
      hábito de 5 días/semana no puede romper la racha los otros dos (DECISIONS.md §3);
    - **día fallado**: si hay escudo de racha, se gasta uno y la racha se congela —no
      sube, pero no se pierde—; si no, vuelve a cero.
    """
    if programados <= 0:
        return racha_actual, escudos, False
    if dia_cuenta_para_racha(programados, cumplidos):
        return racha_actual + 1, escudos, False
    if escudos > 0 and racha_actual > 0:
        return racha_actual, escudos - 1, True
    return 0, escudos, False


# --- Ligas ---


def liga_de_nivel(nivel: int) -> str:
    for nombre, desde, hasta in game.LEAGUES:
        if desde <= nivel <= hasta:
            return nombre
    return game.LEAGUES[-1][0]
