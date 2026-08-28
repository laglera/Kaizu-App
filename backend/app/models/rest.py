"""Modo descanso: días con HP y racha congelados (DECISIONS.md §2.6).

Cualquier sistema con castigo por fallo necesita una salida legítima, o el usuario que se
va de viaje o cae enfermo vuelve a una cuenta bloqueada y no vuelve a abrirla. Siete días
naturales al año, y **solo se pueden pedir con 24 h de antelación**: esa antelación es lo
que separa planificar de deshacer. Sin ella, el modo descanso es el botón que se pulsa a
las 23:50 cuando el día ya está perdido, y entonces no hay castigo por fallo en absoluto.

Se guardan como periodos con fecha local de inicio y fin, no como un contador de días
gastados. El contador no permitiría responder "¿estaba yo de descanso el 14 de marzo?",
que es exactamente lo que el cierre de día pregunta cuando recupera un backlog.
"""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class RestPeriod(SQLModel, table=True):
    __tablename__ = "rest_period"
    __table_args__ = (
        Index("ix_rest_period_user_fechas", "user_id", "desde", "hasta"),
        CheckConstraint("hasta >= desde", name="ck_rest_period_orden"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # Fechas locales inclusivas, no instantes: el descanso se mide en días del usuario.
    desde: date = Field(sa_column=Column(Date, nullable=False))
    hasta: date = Field(sa_column=Column(Date, nullable=False))

    solicitado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    cancelado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def dias(self) -> int:
        return (self.hasta - self.desde).days + 1

    @property
    def cancelado(self) -> bool:
        return self.cancelado_en is not None

    def cubre(self, dia: date) -> bool:
        return not self.cancelado and self.desde <= dia <= self.hasta
