"""Utilidades de tiempo local.

Todo el juego se mide en días *locales del usuario*: la racha, el cierre y el cooldown de
hábitos. Convertir de UTC a día local en cada sitio que lo necesite es cómo aparecen los
fallos de un día de diferencia, así que la conversión vive solo aquí.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones


def is_valid_timezone(name: str) -> bool:
    return name in available_timezones()


def get_zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"Zona horaria desconocida: {name}") from exc


def local_date(instant: datetime, timezone: str) -> date:
    """Día local de un instante. Si llega sin tzinfo se asume UTC."""
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=UTC)
    return instant.astimezone(get_zone(timezone)).date()


def local_today(timezone: str, now: datetime | None = None) -> date:
    return local_date(now or datetime.now(UTC), timezone)


def local_tomorrow(timezone: str, now: datetime | None = None) -> date:
    """Mañana en local: cuándo entran en vigor los cambios de la lista de hábitos.

    Los cambios nunca aplican al día en curso (DECISIONS.md §2.4), o cambiar el hábito
    difícil por uno fácil a las 23:00 sería una forma de salvar el día.
    """
    return local_today(timezone, now) + timedelta(days=1)
