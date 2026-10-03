"""Un registro por usuario y día local con el resultado del cierre (DECISIONS.md §4.5).

Guarda cuántas tareas de cada día tocaban y cuántas se hicieron, tal como estaban al
cerrarse. Es lo que pintan el resumen anual y el calendario del panel: leer 365 filas de
aquí, y no recalcular sobre todo el histórico de registros en cada visita, sabiendo además
que la lista de hábitos de entonces ya no es la de ahora.

El `UniqueConstraint(user_id, fecha_local)` es la segunda barrera —la primera es
`scheduler_run`— contra cerrar dos veces el mismo día al recuperar un backlog.

Hasta ADR-046 también guardaba la vida antes y después, la racha y el bonus de XP.
"""

from datetime import date, datetime

from sqlalchemy import Column, Date, ForeignKey, Integer, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class DayClose(SQLModel, table=True):
    __tablename__ = "day_close"
    __table_args__ = (UniqueConstraint("user_id", "fecha_local", name="uq_day_close_user_fecha"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    fecha_local: date = Field(sa_column=Column(Date, nullable=False))

    habitos_programados: int = Field(default=0, ge=0)
    habitos_cumplidos: int = Field(default=0, ge=0)

    cerrado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    @property
    def dia_perfecto(self) -> bool:
        return self.habitos_programados > 0 and self.habitos_cumplidos >= self.habitos_programados
