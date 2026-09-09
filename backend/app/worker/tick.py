"""Un tick del worker, ejecutable desde fuera del worker (ADR-041).

El planificador de `app.worker.scheduler` necesita un proceso vivo, y hay hostings
—Render en su plan gratuito, entre otros— que no ofrecen ninguno. Sin worker, el cierre de
día no ocurre: nadie pierde vida por fallar, nadie la gana por cumplir y las rachas no
avanzan. La aplicación parece funcionar y no lo hace, que es peor que estar caída.

Este módulo empaqueta lo que el planificador haría en una hora, para que un cron externo
pueda provocarlo con una petición HTTP. **No sustituye al worker**: cuando hay proceso
propio, ese sigue siendo el camino, y esto queda inerte.

Dos cosas que aquí no son adorno:

**La recuperación de huecos.** Un cron externo no es puntual —el de GitHub Actions se
retrasa con frecuencia y a veces se salta una ejecución entera—, y los jobs de barrido
deciden a quién tocan mirando qué zonas horarias cruzan *ahora* su hora local. Llamarlos
con el reloj de ahora deja sin cerrar el día de quien cruzó su corte durante el hueco. Por
eso cada tick mira hasta dónde llegó el anterior —la fila de `heartbeat`, que ya existía— y
repite el barrido hora a hora hasta ponerse al día.

**El tope.** Volver después de una caída de tres días no puede ser un barrido de setenta
horas dentro de una petición HTTP. Se cubren las últimas `CRON_MAX_CATCHUP_HOURS` y el
resto lo recoge el propio cierre de día, que arrastra los días pendientes de cada usuario
la siguiente vez que cruza su corte.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.config import settings
from app.db.session import engine
from app.models.scheduler_run import SchedulerRun
from app.worker import jobs

logger = logging.getLogger(__name__)

_FORMATO_HORA = "%Y-%m-%dT%H"

# Jobs que barren zonas horarias: lo que hacen depende de qué hora local es en este
# instante, así que al recuperar un hueco hay que repetirlos una vez por cada hora perdida.
POR_HORA: tuple[tuple[str, Callable[[datetime], object]], ...] = (
    ("close_day", jobs.close_day),
    ("remind_pending", jobs.remind_pending),
    ("purge_evidence", jobs.purge_evidence),
    ("suggest_adjustments", jobs.suggest_adjustments),
)

# Jobs que miran el estado de la base de datos y no el reloj de nadie: un plazo vencido
# sigue vencido. Repetirlos por cada hora recuperada daría exactamente el mismo resultado,
# así que corren una sola vez por tick.
DEL_INSTANTE: tuple[tuple[str, Callable[[datetime], object]], ...] = (
    ("resolve_jury", jobs.resolve_jury),
    ("close_season", jobs.close_season),
    ("close_challenges", jobs.close_challenges),
    ("sync_integrations", jobs.sync_integrations),
    ("check_plausibility", jobs.check_plausibility),
)


def ultima_hora_cubierta() -> datetime | None:
    """Hora UTC del último latido registrado, o None si nunca ha corrido nada.

    Se lee del `run_key` y no del `started_at`: el primero dice qué hora quedó cubierta,
    el segundo cuándo se ejecutó, y al recuperar un hueco no son lo mismo. Como el formato
    es ISO, el mayor alfabéticamente es también el más reciente.
    """
    with Session(engine) as session:
        ultima = session.exec(
            select(func.max(SchedulerRun.run_key)).where(SchedulerRun.job_name == "heartbeat")
        ).one()
    if not ultima:
        return None
    try:
        return datetime.strptime(str(ultima), _FORMATO_HORA).replace(tzinfo=UTC)
    except ValueError:
        # Una clave con otro formato es de una versión anterior: se ignora y este tick
        # cubre solo su hora, que es el comportamiento seguro.
        logger.warning("Clave de latido no interpretable", extra={"run_key": ultima})
        return None


def horas_a_cubrir(now_utc: datetime, max_horas: int | None = None) -> list[datetime]:
    """Horas UTC que este tick tiene que barrer, de la más antigua a la actual.

    Siempre devuelve al menos la hora actual: dos ticks en la misma hora no son un
    problema —`record_run` los hace idempotentes— y sí lo sería que un tick no hiciera
    nada porque el anterior ya pasó por ahí, dejando fuera a quien se registró entre medias.
    """
    max_horas = max_horas or settings.CRON_MAX_CATCHUP_HOURS
    actual = now_utc.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    ultima = ultima_hora_cubierta()
    if ultima is None or ultima >= actual:
        return [actual]

    horas = []
    hora = ultima + timedelta(hours=1)
    while hora <= actual:
        horas.append(hora)
        hora += timedelta(hours=1)
    if len(horas) > max_horas:
        # Se conservan las más recientes: son las que todavía pueden servir para algo. Los
        # días que queden sin cerrar más atrás los arrastra `close_day` por su cuenta.
        omitidas = len(horas) - max_horas
        horas = horas[-max_horas:]
        logger.warning(
            "El disparador vuelve de un hueco largo y se salta las horas más viejas",
            extra={"omitidas": omitidas, "cubiertas": len(horas)},
        )
    return horas


def _ejecutar(nombre: str, job: Callable[[datetime], object], momento: datetime) -> int:
    """Ejecuta un job y devuelve su cifra. Un job que revienta no tumba el tick entero.

    Los jobs ya se protegen por dentro usuario a usuario; esto cubre lo que quede fuera de
    esos bucles. Aquí importa más que el resto del tick corra: si `sync_integrations` se
    cae porque Strava no responde, el cierre de día no puede quedarse sin hacer por eso.
    """
    try:
        resultado = job(momento)
    except Exception:  # noqa: BLE001
        logger.exception("Job fallido en el tick", extra={"job": nombre, "hora": momento})
        return 0
    return resultado if isinstance(resultado, int) else 0


def ejecutar(now_utc: datetime | None = None) -> dict[str, object]:
    """Corre el tick completo y devuelve qué hizo.

    El resumen no es decorativo: es lo único que ve quien dispara el cron. Un tick que
    responde 200 después de no haber cerrado nada teniendo usuarios activos es un worker
    roto que por fuera parece sano, y estas cifras son lo que permite notarlo.
    """
    comienzo = time.monotonic()
    now_utc = (now_utc or datetime.now(UTC)).astimezone(UTC)
    horas = horas_a_cubrir(now_utc)

    resultados: dict[str, int] = {}
    for hora in horas:
        # El latido va primero: marca la hora como cubierta antes de barrerla, así que un
        # tick que muera a la mitad no vuelve a intentar la misma hora indefinidamente.
        # Lo que se pierda de esa hora lo recuperan los propios jobs, que son idempotentes
        # y arrastran su trabajo pendiente.
        jobs.heartbeat(hora)
        for nombre, job in POR_HORA:
            resultados[nombre] = resultados.get(nombre, 0) + _ejecutar(nombre, job, hora)

    for nombre, job in DEL_INSTANTE:
        resultados[nombre] = _ejecutar(nombre, job, now_utc)

    duracion = round(time.monotonic() - comienzo, 3)
    logger.info(
        "Tick externo ejecutado",
        extra={"horas": len(horas), "segundos": duracion, **resultados},
    )
    return {
        "horas": [hora.strftime(_FORMATO_HORA) for hora in horas],
        "jobs": resultados,
        "segundos": duracion,
    }
