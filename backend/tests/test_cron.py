"""Disparador externo del worker (ADR-040).

Lo que se prueba aquí es lo que distingue a esta pieza de una llamada HTTP cualquiera: que
sin clave no existe, que una clave equivocada no entra, que un tick que llega tarde
recupera las horas perdidas —sin lo cual el cierre de día se salta a quien cruzó su corte
durante el hueco— y que un job roto no se lleva por delante a los demás.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import select

from app.core.config import settings
from app.models.scheduler_run import SchedulerRun
from app.worker import jobs, tick

CLAVE = "c" * 32
RUTA = f"{settings.API_V1_PREFIX}/cron/tick"


@pytest.fixture(name="worker_db")
def worker_db_fixture(engine, monkeypatch):
    """Apunta los jobs a la base de datos de la suite.

    Los jobs abren su propia sesión contra el engine del proceso —no reciben la del
    request, porque el worker corre fuera de FastAPI— así que sin esto escribirían en el
    Postgres de verdad en lugar de en el SQLite del test.
    """
    monkeypatch.setattr(jobs, "engine", engine)
    monkeypatch.setattr(tick, "engine", engine)
    return engine


@pytest.fixture(name="con_clave")
def con_clave_fixture(monkeypatch):
    monkeypatch.setattr(settings, "CRON_SECRET_KEY", CLAVE)
    return CLAVE


# --- La puerta ---


def test_sin_clave_configurada_la_ruta_no_existe(client, monkeypatch):
    """Sin `CRON_SECRET_KEY`, indistinguible de una ruta que no está."""
    monkeypatch.setattr(settings, "CRON_SECRET_KEY", "")
    assert client.post(RUTA).status_code == 404


def test_clave_demasiado_corta_no_habilita_nada(client, monkeypatch):
    """Detrás de esta ruta está el juego entero: una clave de andar por casa no vale."""
    monkeypatch.setattr(settings, "CRON_SECRET_KEY", "corta")
    respuesta = client.post(RUTA, headers={"X-Cron-Key": "corta"})
    assert respuesta.status_code == 404


def test_sin_cabecera_no_entra(client, con_clave):
    respuesta = client.post(RUTA)
    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "cron_key_invalida"


def test_clave_incorrecta_no_entra(client, con_clave):
    assert client.post(RUTA, headers={"X-Cron-Key": "x" * 32}).status_code == 401


def test_clave_correcta_ejecuta_el_tick(client, con_clave, worker_db, monkeypatch):
    monkeypatch.setattr(
        tick, "ejecutar", lambda: {"horas": ["2026-01-15T03"], "jobs": {}, "segundos": 0.0}
    )
    respuesta = client.post(RUTA, headers={"X-Cron-Key": CLAVE})
    assert respuesta.status_code == 200
    assert respuesta.json()["horas"] == ["2026-01-15T03"]


# --- La recuperación de huecos ---


def test_primer_tick_cubre_solo_su_hora(worker_db):
    """Sin latido previo no hay hueco que recuperar: no se inventa historia hacia atrás."""
    ahora = datetime(2026, 1, 15, 3, 40, tzinfo=UTC)
    assert tick.horas_a_cubrir(ahora) == [datetime(2026, 1, 15, 3, 0, tzinfo=UTC)]


def test_un_tick_que_llega_tarde_recupera_las_horas_perdidas(worker_db, session):
    """Es la razón de ser del módulo.

    Los jobs de barrido miran qué zonas horarias cruzan *ahora* su hora local. Si el cron
    se salta tres ejecuciones y solo se llama con el reloj de ahora, quien cruzó su corte
    durante ese hueco se queda sin cerrar el día y sin que nada lo señale.
    """
    jobs.record_run(session, "heartbeat", "2026-01-15T00")
    horas = tick.horas_a_cubrir(datetime(2026, 1, 15, 3, 40, tzinfo=UTC))
    assert [h.hour for h in horas] == [1, 2, 3]


def test_la_hora_ya_cubierta_se_repite_igual(worker_db, session):
    """Dos ticks en la misma hora no son un problema —todo es idempotente— y un tick que
    no hace nada porque el anterior ya pasó sí lo sería: deja fuera a quien se registró
    entre medias."""
    jobs.record_run(session, "heartbeat", "2026-01-15T03")
    horas = tick.horas_a_cubrir(datetime(2026, 1, 15, 3, 50, tzinfo=UTC))
    assert horas == [datetime(2026, 1, 15, 3, 0, tzinfo=UTC)]


def test_volver_de_una_caida_larga_no_barre_cien_horas(worker_db, session, monkeypatch):
    """El tope no es una optimización: es lo que impide que la vuelta de una caída de tres
    días sea un barrido de setenta horas dentro de una petición HTTP."""
    monkeypatch.setattr(settings, "CRON_MAX_CATCHUP_HOURS", 6)
    jobs.record_run(session, "heartbeat", "2026-01-10T00")
    horas = tick.horas_a_cubrir(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert len(horas) == 6
    # Se conservan las más recientes, que son las que todavía pueden servir para algo.
    assert horas[-1] == datetime(2026, 1, 15, 3, 0, tzinfo=UTC)


def test_una_clave_de_latido_ilegible_no_rompe_el_tick(worker_db, session):
    """Una fila de una versión anterior no puede dejar el cierre de día sin correr."""
    jobs.record_run(session, "heartbeat", "formato-viejo")
    assert tick.horas_a_cubrir(datetime(2026, 1, 15, 3, 0, tzinfo=UTC)) == [
        datetime(2026, 1, 15, 3, 0, tzinfo=UTC)
    ]


# --- El tick completo ---


def test_el_tick_marca_como_cubierta_cada_hora_que_barre(worker_db, session):
    jobs.record_run(session, "heartbeat", "2026-01-15T01")
    tick.ejecutar(datetime(2026, 1, 15, 3, 30, tzinfo=UTC))
    claves = set(
        session.exec(select(SchedulerRun.run_key).where(SchedulerRun.job_name == "heartbeat"))
    )
    assert {"2026-01-15T01", "2026-01-15T02", "2026-01-15T03"} <= claves


def test_los_jobs_por_hora_corren_una_vez_por_hora_recuperada(worker_db, session, monkeypatch):
    llamadas: list[datetime] = []
    monkeypatch.setattr(
        tick, "POR_HORA", (("close_day", lambda momento: llamadas.append(momento) or 0),)
    )
    monkeypatch.setattr(tick, "DEL_INSTANTE", ())
    jobs.record_run(session, "heartbeat", "2026-01-15T00")
    tick.ejecutar(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert [m.hour for m in llamadas] == [1, 2, 3]


def test_los_jobs_de_estado_corren_una_sola_vez(worker_db, session, monkeypatch):
    """Un plazo vencido sigue vencido: repetirlos por hora daría el mismo resultado."""
    llamadas: list[datetime] = []
    monkeypatch.setattr(tick, "POR_HORA", ())
    monkeypatch.setattr(
        tick, "DEL_INSTANTE", (("resolve_jury", lambda momento: llamadas.append(momento) or 0),)
    )
    jobs.record_run(session, "heartbeat", "2026-01-15T00")
    tick.ejecutar(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert len(llamadas) == 1


def test_un_job_roto_no_impide_que_corran_los_demas(worker_db, monkeypatch):
    """El cierre de día no puede quedarse sin hacer porque Strava no responda."""

    def revienta(_momento):
        raise RuntimeError("el proveedor no contesta")

    monkeypatch.setattr(
        tick,
        "POR_HORA",
        (("sync_integrations", revienta), ("close_day", lambda _m: 7)),
    )
    monkeypatch.setattr(tick, "DEL_INSTANTE", ())
    resultado = tick.ejecutar(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert resultado["jobs"] == {"sync_integrations": 0, "close_day": 7}


def test_el_resumen_dice_lo_que_hizo(worker_db, monkeypatch):
    """Un tick que responde 200 sin haber cerrado nada es un worker roto que parece sano:
    el detalle es lo único que permite notarlo desde fuera."""
    monkeypatch.setattr(tick, "POR_HORA", (("close_day", lambda _m: 3),))
    monkeypatch.setattr(tick, "DEL_INSTANTE", ())
    resultado = tick.ejecutar(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert resultado["jobs"]["close_day"] == 3
    assert resultado["horas"] == ["2026-01-15T03"]
    assert isinstance(resultado["segundos"], float)


def test_el_tick_acumula_lo_hecho_en_cada_hora(worker_db, session, monkeypatch):
    monkeypatch.setattr(tick, "POR_HORA", (("close_day", lambda _m: 2),))
    monkeypatch.setattr(tick, "DEL_INSTANTE", ())
    jobs.record_run(session, "heartbeat", "2026-01-15T01")
    resultado = tick.ejecutar(datetime(2026, 1, 15, 3, 0, tzinfo=UTC))
    assert resultado["jobs"]["close_day"] == 4  # dos horas recuperadas, dos cierres cada una


def test_el_tick_sin_argumento_usa_el_reloj(worker_db):
    resultado = tick.ejecutar()
    esperado = datetime.now(UTC).strftime("%Y-%m-%dT%H")
    anterior = (datetime.now(UTC) - timedelta(hours=1)).strftime("%Y-%m-%dT%H")
    assert resultado["horas"][-1] in (esperado, anterior)
