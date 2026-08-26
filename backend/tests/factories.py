"""Factories de datos de prueba.

Con un solo modelo en Fase 0 esto parece exagerado; existe ahora para que Fase 1 añada
`UserFactory`/`HabitFactory` al lado en vez de sembrar diccionarios a mano por cada test.
"""

from datetime import UTC, datetime

import factory

from app.models.scheduler_run import SchedulerRun


class SchedulerRunFactory(factory.Factory):
    class Meta:
        model = SchedulerRun

    job_name = "heartbeat"
    run_key = factory.Sequence(lambda n: f"2026-01-01T{n:02d}")
    started_at = factory.LazyFunction(lambda: datetime.now(UTC))
    ok = True
    detail = None
