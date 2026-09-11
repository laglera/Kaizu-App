"""Utilidades de tiempo local.

Todo el juego se mide en días *locales del usuario*: la racha, el cierre y el cooldown de
hábitos. Convertir de UTC a día local en cada sitio que lo necesite es cómo aparecen los
fallos de un día de diferencia, así que la conversión vive solo aquí.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from app.core.config import settings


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


def local_game_date(instant: datetime, timezone: str) -> date:
    """El día de juego de un instante: el día local, pero terminando a la hora de corte.

    El día no acaba a medianoche sino cuando se cierra, a las 04:00 locales (DECISIONS.md
    §3): quien registra su lectura a la 01:30 la vive como «anoche», y penalizarlo es la
    clase de injusticia que produce reseñas de una estrella. Con el día cambiando a las
    00:00, ese registro caía en el día siguiente y el de la noche se cerraba como fallado
    dos horas y media después: el corte a las 04:00 retrasaba el cierre, pero no daba
    ninguna gracia.

    La resta se hace en hora de pared local, así que un cambio de hora no mueve el corte.
    """
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=UTC)
    local = instant.astimezone(get_zone(timezone))
    return (local - timedelta(hours=settings.DAY_CLOSE_HOUR_LOCAL)).date()


def local_today(timezone: str, now: datetime | None = None) -> date:
    """El día de juego en curso: el que se registra, se enseña en «Hoy» y se cerrará."""
    return local_game_date(now or datetime.now(UTC), timezone)


def local_tomorrow(timezone: str, now: datetime | None = None) -> date:
    """Mañana en local: cuándo entran en vigor los cambios de la lista de hábitos.

    Los cambios nunca aplican al día en curso (DECISIONS.md §2.4), o cambiar el hábito
    difícil por uno fácil a las 23:00 sería una forma de salvar el día.
    """
    return local_today(timezone, now) + timedelta(days=1)
