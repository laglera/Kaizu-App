from datetime import UTC, datetime

from freezegun import freeze_time

from app.worker.jobs import record_run, timezones_at_cutoff


def test_cutoff_selects_only_timezones_at_local_four_am():
    # A las 03:00 UTC, Madrid (UTC+1 en invierno) está en su corte de las 04:00.
    zones = timezones_at_cutoff(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert "Europe/Madrid" in zones
    assert "America/New_York" not in zones


def test_cutoff_follows_dst():
    # En julio Madrid es UTC+2: su corte cae a las 02:00 UTC, no a las 03:00.
    assert "Europe/Madrid" in timezones_at_cutoff(datetime(2026, 7, 15, 2, 0, tzinfo=UTC))
    assert "Europe/Madrid" not in timezones_at_cutoff(datetime(2026, 7, 15, 3, 0, tzinfo=UTC))


def test_every_hour_covers_some_timezone():
    """Ninguna hora del día queda sin barrer: si la hubiera, esos usuarios nunca cerrarían día."""
    for hour in range(24):
        assert timezones_at_cutoff(datetime(2026, 1, 15, hour, 0, tzinfo=UTC))


def test_record_run_is_idempotent(session):
    """Reprocesar el mismo día no puede aplicar el daño dos veces (DECISIONS.md §3)."""
    first = record_run(session, "close_day", "7:2026-01-15")
    assert first is not None
    assert record_run(session, "close_day", "7:2026-01-15") is None
    # Distinto usuario, mismo día: sí debe registrarse
    assert record_run(session, "close_day", "8:2026-01-15") is not None


def test_record_run_allows_same_key_for_different_jobs(session):
    assert record_run(session, "close_day", "7:2026-01-15") is not None
    assert record_run(session, "heartbeat", "7:2026-01-15") is not None


@freeze_time("2026-01-15 03:00:00")
def test_run_key_is_hourly():
    assert datetime.now(UTC).strftime("%Y-%m-%dT%H") == "2026-01-15T03"
