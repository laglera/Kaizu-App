"""La aritmética del juego (DECISIONS.md §2).

Son funciones puras, así que aquí se puede comprobar la tabla de balance entera sin
levantar nada. Es la lógica que decide cuánto duele fallar y la que más caro sale
equivocar: si esta suite pasa, el resto del sistema solo tiene que llamarla bien.
"""

from decimal import Decimal

import pytest

from app.core import game, scoring
from app.models.enums import Difficulty


class TestDeltaHP:
    """La tabla de simulación a 30 días de DECISIONS.md §2.1, columna 'Δ HP/día'."""

    @pytest.mark.parametrize(
        ("cumplidos", "esperado"),
        [(4, "10"), (3, "2.5"), (2, "-5"), (1, "-12.5"), (0, "-20")],
    )
    def test_tabla_de_balance_con_cuatro_habitos(self, cumplidos, esperado):
        assert scoring.delta_hp(4, cumplidos) == Decimal(esperado)

    @pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
    def test_el_dia_perfecto_siempre_cura_lo_mismo(self, n):
        """La normalización por número de hábitos es lo que impide el gaming de tener
        menos: con 3 o con 5, cumplirlos todos vale exactamente +10."""
        assert scoring.delta_hp(n, n) == game.HEAL_FULL_SUCCESS_DAY

    @pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
    def test_el_dia_fallado_siempre_duele_lo_mismo(self, n):
        assert scoring.delta_hp(n, 0) == -game.DAMAGE_FULL_FAIL_DAY

    def test_perder_pesa_el_doble_que_ganar(self):
        assert game.DAMAGE_FULL_FAIL_DAY == 2 * game.HEAL_FULL_SUCCESS_DAY

    def test_dos_de_cada_tres_es_el_punto_de_equilibrio(self):
        """La frase del onboarding tiene que ser cierta: 2/3 no sangra, 1/2 sí."""
        assert scoring.delta_hp(3, 2) >= 0
        assert scoring.delta_hp(6, 4) >= 0
        assert scoring.delta_hp(4, 2) < 0

    def test_un_dia_sin_habitos_programados_es_neutro(self):
        assert scoring.delta_hp(0, 0) == Decimal(0)

    def test_cumplir_mas_de_lo_programado_no_da_extra(self):
        """Blindaje contra datos incoherentes: un log de un hábito que ese día ya no
        contaba no puede convertirse en curación por encima del tope."""
        assert scoring.delta_hp(3, 9) == game.HEAL_FULL_SUCCESS_DAY


class TestAplicarHP:
    def test_no_baja_de_cero(self):
        assert scoring.aplicar_hp(Decimal(5), Decimal(-20), 100) == Decimal(0)

    def test_no_sube_del_maximo(self):
        assert scoring.aplicar_hp(Decimal(95), Decimal(10), 100) == Decimal(100)

    def test_el_redondeo_no_acumula_error(self):
        """Con 3 hábitos el daño por hábito es 6,666…: en coma flotante ese resto se
        acumularía día tras día sobre el mismo saldo. Con Decimal a dos cifras, no."""
        hp = Decimal(100)
        for _ in range(30):
            hp = scoring.aplicar_hp(hp, scoring.delta_hp(3, 2), 100)
        assert hp == Decimal("100.00")


class TestNiveles:
    def test_el_nivel_cincuenta_cuesta_lo_que_dice_el_documento(self):
        assert scoring.xp_acumulado_para_nivel(50) == 26_950

    def test_cada_salto_sigue_la_formula(self):
        for nivel in range(1, game.MAX_LEVEL):
            salto = scoring.xp_acumulado_para_nivel(nivel + 1) - scoring.xp_acumulado_para_nivel(
                nivel
            )
            assert salto == game.XP_LEVEL_BASE + game.XP_LEVEL_STEP * nivel

    @pytest.mark.parametrize(
        ("xp", "nivel"), [(0, 1), (69, 1), (70, 2), (26_949, 49), (26_950, 50)]
    )
    def test_nivel_para_xp(self, xp, nivel):
        assert scoring.nivel_para_xp(xp) == nivel

    def test_el_nivel_tiene_tope(self):
        assert scoring.nivel_para_xp(10_000_000) == game.MAX_LEVEL

    def test_nivel_y_xp_son_consistentes_en_todo_el_recorrido(self):
        for nivel in range(1, game.MAX_LEVEL + 1):
            assert scoring.nivel_para_xp(scoring.xp_acumulado_para_nivel(nivel)) == nivel

    def test_progreso_en_el_nivel_maximo_no_inventa_denominador(self):
        _, dentro, total = scoring.progreso_de_nivel(999_999)
        assert (dentro, total) == (0, 0)

    def test_progreso_a_mitad_de_nivel(self):
        xp = scoring.xp_acumulado_para_nivel(5) + 30
        nivel, dentro, total = scoring.progreso_de_nivel(xp)
        assert nivel == 5
        assert dentro == 30
        assert total == game.XP_LEVEL_BASE + game.XP_LEVEL_STEP * 5


class TestXPPorHabito:
    def test_dificultad_multiplica(self):
        assert scoring.xp_por_habito(Difficulty.FACIL, 0) == 10
        assert scoring.xp_por_habito(Difficulty.MEDIO, 0) == 15
        assert scoring.xp_por_habito(Difficulty.DIFICIL, 0) == 20

    @pytest.mark.parametrize(("racha", "bonus"), [(0, "0"), (6, "0"), (7, "0.10"), (28, "0.40")])
    def test_bonus_por_semanas_completas(self, racha, bonus):
        assert scoring.bonus_racha(racha) == Decimal(bonus)

    def test_el_bonus_tiene_tope(self):
        assert scoring.bonus_racha(365) == game.STREAK_BONUS_CAP

    def test_la_racha_larga_no_dispara_el_xp(self):
        """Con el tope, un año de racha vale un 50% más, no diez veces más: el sistema
        tiene que seguir siendo alcanzable para quien empieza hoy."""
        assert scoring.xp_por_habito(Difficulty.DIFICIL, 365) == 30


class TestRacha:
    def test_el_dia_cumplido_suma(self):
        assert scoring.resultado_racha(4, 4, 4, escudos=0) == (5, 0, False)

    def test_dos_de_tres_mantiene_la_racha_viva(self):
        assert scoring.resultado_racha(4, 3, 2, escudos=0)[0] == 5

    def test_el_dia_fallado_la_rompe(self):
        assert scoring.resultado_racha(10, 4, 1, escudos=0) == (0, 0, False)

    def test_el_escudo_la_congela_y_se_gasta(self):
        racha, escudos, usado = scoring.resultado_racha(10, 4, 1, escudos=1)
        assert (racha, escudos, usado) == (10, 0, True)

    def test_el_escudo_no_se_gasta_sin_racha_que_salvar(self):
        assert scoring.resultado_racha(0, 4, 0, escudos=2) == (0, 2, False)

    def test_un_dia_sin_habitos_ni_suma_ni_rompe(self):
        """El hábito de 5 días/semana no puede romper la racha los otros dos, ni
        regalarla: si no había nada programado, el día no cuenta en ninguna dirección."""
        assert scoring.resultado_racha(9, 0, 0, escudos=0) == (9, 0, False)


class TestLigas:
    @pytest.mark.parametrize(
        ("nivel", "liga"),
        [
            (1, "Bronce"),
            (10, "Bronce"),
            (11, "Plata"),
            (30, "Oro"),
            (41, "Diamante"),
            (50, "Diamante"),
        ],
    )
    def test_mapeo_de_ligas(self, nivel, liga):
        assert scoring.liga_de_nivel(nivel) == liga

    def test_las_ligas_cubren_todos_los_niveles_sin_solaparse(self):
        cubiertos = [n for _, desde, hasta in game.LEAGUES for n in range(desde, hasta + 1)]
        assert cubiertos == list(range(1, game.MAX_LEVEL + 1))
