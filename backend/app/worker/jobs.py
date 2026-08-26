"""Jobs del worker.

Fase 0 solo trae `heartbeat`, pero deliberadamente con la misma forma que tendrá el
cierre de día de Fase 2: se ejecuta por franja horaria y se registra con clave de
idempotencia, de modo que la lógica real se enchufa sin rediseñar el worker.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, available_timezones

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.config import settings
from app.db.session import engine
from app.models.scheduler_run import SchedulerRun

logger = logging.getLogger(__name__)


def timezones_at_cutoff(now_utc: datetime | None = None) -> list[str]:
    """Zonas horarias cuya hora local es justo la hora de corte (04:00 por defecto).

    El job no corre "a medianoche" en absoluto (DECISIONS.md §3): barre las zonas hora a
    hora y cierra el día de quienes acaban de cruzar su propio corte.
    """
    now_utc = now_utc or datetime.now(UTC)
    return sorted(
        tz
        for tz in available_timezones()
        if now_utc.astimezone(ZoneInfo(tz)).hour == settings.DAY_CLOSE_HOUR_LOCAL
    )


def record_run(
    session: Session, job_name: str, run_key: str, detail: dict | None = None
) -> SchedulerRun | None:
    """Registra una ejecución. Devuelve None si esa clave ya se procesó (idempotencia).

    Es la pieza que impide el daño doble cuando el worker recupera un backlog tras una
    caída, y la que permite re-ejecutar un cierre sin efectos secundarios.
    """
    run = SchedulerRun(job_name=job_name, run_key=run_key, detail=detail)
    try:
        session.add(run)
        session.commit()
    except IntegrityError:
        session.rollback()
        logger.info("Ejecución ya registrada, se omite", extra={"job": job_name, "key": run_key})
        return None
    session.refresh(run)
    return run


def heartbeat() -> None:
    """Job de prueba de la Fase 0: demuestra worker -> DB -> registro idempotente."""
    now = datetime.now(UTC)
    run_key = now.strftime("%Y-%m-%dT%H")
    zones = timezones_at_cutoff(now)
    with Session(engine) as session:
        run = record_run(
            session,
            job_name="heartbeat",
            run_key=run_key,
            detail={"timezones_at_cutoff": len(zones), "sample": zones[:5]},
        )
        if run is None:
            return
        run.finished_at = datetime.now(UTC)
        session.add(run)
        session.commit()
    logger.info(
        "Heartbeat ejecutado",
        extra={"run_key": run_key, "timezones_at_cutoff": len(zones)},
    )


def close_day() -> None:
    """Cierre de día. Placeholder de Fase 0 — la lógica de HP/racha llega en Fase 2.

    Cuando se implemente: por cada zona en `timezones_at_cutoff()`, para cada usuario de
    esa zona con `fecha_ultimo_cierre` anterior al día que acaba de terminar, procesar el
    backlog día a día con `run_key = f"{user_id}:{fecha_local}"`.
    """
    zones = timezones_at_cutoff()
    logger.info("close_day pendiente de Fase 2", extra={"timezones_at_cutoff": len(zones)})
