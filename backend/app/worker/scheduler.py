"""Worker de tareas programadas (APScheduler).

Se arranca como proceso independiente (`python -m app.worker.scheduler`), no dentro del
proceso web: con más de una réplica de la API, un scheduler embebido ejecutaría cada job
tantas veces como réplicas haya. Migración prevista a Celery + Redis en Fase 3, cuando
lleguen las notificaciones push.
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import settings
from app.core.logging import setup_logging
from app.observability import init_sentry
from app.worker.jobs import (
    check_plausibility,
    close_challenges,
    close_day,
    close_season,
    heartbeat,
    purge_evidence,
    remind_pending,
    resolve_jury,
    suggest_adjustments,
    sync_integrations,
)

logger = logging.getLogger(__name__)


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="UTC")
    trigger = CronTrigger(minute=settings.SCHEDULER_TICK_MINUTE, timezone="UTC")
    scheduler.add_job(
        heartbeat,
        trigger=trigger,
        id="heartbeat",
        max_instances=1,
        # Tras una caída: una sola ejecución de recuperación, no una por cada hora perdida.
        coalesce=True,
        misfire_grace_time=3600,
    )
    # Los jobs de juego comparten disparador —una vez por hora—: los tres primeros
    # deciden a quién tocan mirando qué zonas horarias acaban de cruzar *su* umbral, y el
    # reparto por horas locales lo hace el job y no el planificador. `resolve_jury` no
    # mira zonas: su plazo se cuenta en horas desde que se subió la evidencia.
    for job, nombre in (
        (close_day, "close_day"),
        (remind_pending, "remind_pending"),
        (purge_evidence, "purge_evidence"),
        (resolve_jury, "resolve_jury"),
        (close_season, "close_season"),
        (close_challenges, "close_challenges"),
        (suggest_adjustments, "suggest_adjustments"),
        (sync_integrations, "sync_integrations"),
        (check_plausibility, "check_plausibility"),
    ):
        scheduler.add_job(
            job,
            trigger=trigger,
            id=nombre,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
    return scheduler


def main() -> None:
    setup_logging()
    init_sentry()
    scheduler = build_scheduler()
    logger.info(
        "Worker arrancado",
        extra={"jobs": [j.id for j in scheduler.get_jobs()], "env": settings.ENV},
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Worker detenido")


if __name__ == "__main__":
    main()
