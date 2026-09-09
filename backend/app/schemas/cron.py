"""Respuesta del disparador externo del worker (ADR-041)."""

from pydantic import BaseModel, Field


class TickOut(BaseModel):
    """Qué ha hecho el tick. Es lo único que ve quien dispara el cron.

    Se devuelve el detalle y no un `{"ok": true}` porque el fallo característico de esta
    pieza es silencioso: un tick que responde 200 sin haber cerrado ningún día teniendo
    usuarios activos es un worker roto que por fuera parece sano.
    """

    horas: list[str] = Field(description="Horas UTC barridas, de la más antigua a la actual")
    jobs: dict[str, int] = Field(description="Cuántas cosas hizo cada job en total")
    segundos: float = Field(description="Lo que ha tardado el tick entero")
