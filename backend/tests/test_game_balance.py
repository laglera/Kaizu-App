"""La lógica de balance es pura, determinista y crítica: se testea desde la Fase 0
aunque los servicios que la consumen lleguen en la Fase 2 (DECISIONS.md §7)."""

from decimal import Decimal

from app.core import game


def delta_hp(n_habitos: int, n_cumplidos: int) -> Decimal:
    """Delta de HP de un día, normalizado por número de hábitos activos (§2.1)."""
    fallados = n_habitos - n_cumplidos
    # Se divide una sola vez, al final: dividir primero introduce error de redondeo
    # y el punto de equilibrio de 2/3 dejaría de dar exactamente cero.
    ganado = game.HEAL_FULL_SUCCESS_DAY * n_cumplidos - game.DAMAGE_FULL_FAIL_DAY * fallados
    return ganado / Decimal(n_habitos)


def test_perfect_day_heals_the_full_amount():
    assert delta_hp(4, 4) == game.HEAL_FULL_SUCCESS_DAY


def test_failed_day_costs_the_full_damage():
    assert delta_hp(4, 0) == -game.DAMAGE_FULL_FAIL_DAY


def test_damage_is_independent_of_habit_count():
    """El antifarmeo de §2.1: reducir hábitos no puede ser estrictamente mejor."""
    assert delta_hp(3, 0) == delta_hp(5, 0) == -game.DAMAGE_FULL_FAIL_DAY
    assert delta_hp(3, 3) == delta_hp(5, 5) == game.HEAL_FULL_SUCCESS_DAY


def test_break_even_is_two_thirds():
    """Punto de equilibrio declarado: cumplir 2 de cada 3 (§2.1)."""
    assert delta_hp(3, 2) == 0
    assert delta_hp(3, 3) > 0
    assert delta_hp(3, 1) < 0


def test_streak_counts_when_delta_is_not_negative():
    """Un día cuenta para la racha si su delta de HP no es negativo (§2.3)."""
    assert delta_hp(3, 2) >= 0  # cuenta
    assert delta_hp(4, 2) < 0  # no cuenta


def test_block_arrives_on_day_five_when_abandoning():
    """Quien abandona del todo tiene 5 días de margen antes del bloqueo (§2.1)."""
    hp = Decimal(game.HP_MAX)
    for day in range(1, 11):
        hp += delta_hp(4, 0)
        if hp <= 0:
            assert day == 5
            break
    else:
        raise AssertionError("nunca llegó al bloqueo")


def test_half_compliance_blocks_around_day_twenty():
    hp = Decimal(game.HP_MAX)
    day = 0
    while hp > 0:
        day += 1
        hp += delta_hp(4, 2)
    assert day == 20


def test_xp_curve_totals_the_documented_amount():
    """26.950 XP acumulados hasta el nivel 50 (§2.2)."""
    total = sum(game.XP_LEVEL_BASE + game.XP_LEVEL_STEP * n for n in range(1, game.MAX_LEVEL))
    assert total == 26_950


def test_streak_bonus_is_capped():
    weeks = 20
    bonus = min(game.STREAK_BONUS_PER_WEEK * weeks, game.STREAK_BONUS_CAP)
    assert bonus == Decimal("0.50")


def test_unblock_does_not_restore_full_hp():
    """El bloqueo debe costar algo, pero la salida está a 24 h (§2.1)."""
    assert 0 < game.HP_ON_UNBLOCK < game.HP_MAX
