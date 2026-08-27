"""Conversión a día local.

Es la pieza de la que dependen la racha, el cierre de día y la fecha de efecto de los
cambios de hábitos. Un error de un día aquí se traduce en rachas rotas sin motivo, que es
de las cosas que hacen abandonar una app de hábitos.
"""

from datetime import UTC, date, datetime

import pytest

from app.core.time import is_valid_timezone, local_date, local_today, local_tomorrow


def test_zonas_horarias_validas_e_invalidas():
    assert is_valid_timezone("Europe/Madrid")
    assert is_valid_timezone("America/Bogota")
    assert not is_valid_timezone("Marte/Olympus")
    assert not is_valid_timezone("")


def test_la_medianoche_utc_ya_es_el_dia_siguiente_en_tokio():
    instante = datetime(2026, 8, 26, 23, 30, tzinfo=UTC)
    assert local_date(instante, "Asia/Tokyo") == date(2026, 8, 27)
    assert local_date(instante, "Europe/Madrid") == date(2026, 8, 27)
    # Y todavía es el día anterior al otro lado del Atlántico.
    assert local_date(instante, "America/Bogota") == date(2026, 8, 26)


def test_la_madrugada_local_sigue_siendo_el_dia_anterior_en_utc():
    """01:30 en Madrid es 23:30 UTC del día anterior: el usuario vive el día local."""
    instante = datetime(2026, 8, 27, 1, 30, tzinfo=UTC)
    assert local_date(instante, "Europe/Madrid") == date(2026, 8, 27)
    assert local_date(instante, "Pacific/Honolulu") == date(2026, 8, 26)


def test_un_instante_sin_zona_se_interpreta_como_utc():
    naive = datetime(2026, 8, 26, 23, 30)
    assert local_date(naive, "Asia/Tokyo") == date(2026, 8, 27)


def test_el_cambio_de_hora_no_desplaza_el_dia():
    """Último domingo de octubre de 2026: en España los relojes atrasan a las 03:00."""
    antes = datetime(2026, 10, 25, 0, 30, tzinfo=UTC)  # 02:30 local, aún en verano
    despues = datetime(2026, 10, 25, 1, 30, tzinfo=UTC)  # 02:30 local otra vez, ya invierno
    assert local_date(antes, "Europe/Madrid") == date(2026, 10, 25)
    assert local_date(despues, "Europe/Madrid") == date(2026, 10, 25)


def test_manana_es_siempre_el_dia_siguiente_a_hoy():
    for zona in ("Europe/Madrid", "Asia/Tokyo", "America/Bogota", "Pacific/Kiritimati"):
        assert (local_tomorrow(zona) - local_today(zona)).days == 1


def test_manana_cruza_el_mes_correctamente():
    fin_de_mes = datetime(2026, 8, 31, 12, 0, tzinfo=UTC)
    assert local_tomorrow("Europe/Madrid", fin_de_mes) == date(2026, 9, 1)


def test_una_zona_desconocida_lanza():
    with pytest.raises(ValueError, match="Zona horaria desconocida"):
        local_date(datetime.now(UTC), "Marte/Olympus")
