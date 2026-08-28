"""Un registro por usuario y día local con el resultado del cierre (DECISIONS.md §4.5).

Existe por tres razones distintas y ninguna es opcional:

1. **Auditoría.** "¿Por qué perdí 12 HP el martes?" tiene respuesta porque la fila guarda
   cuántos hábitos había programados, cuántos se cumplieron y el HP antes y después. Sin
   esto, la única explicación posible sería reejecutar el cálculo y esperar que la
   configuración del usuario no haya cambiado desde entonces.
2. **Idempotencia.** El `UniqueConstraint(user_id, fecha_local)` es la segunda barrera
   —la primera es `scheduler_run`— contra aplicar daño dos veces al recuperar un backlog.
3. **La boleta de 30 días.** Sale de leer 30 filas de esta tabla, no de recalcular sobre
   todo el histórico de logs en cada visita a la pantalla.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Column, Date, ForeignKey, Integer, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import HPNumeric, TZDateTime, utcnow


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

    hp_antes: Decimal = Field(sa_column=Column(HPNumeric, nullable=False))
    hp_despues: Decimal = Field(sa_column=Column(HPNumeric, nullable=False))
    # Se guarda además de poder restarse de los dos anteriores: cuando el HP topa en 0 o
    # en el máximo, el delta aplicado y el intentado difieren, y el que explica la
    # mecánica al usuario es este.
    delta_hp: Decimal = Field(sa_column=Column(HPNumeric, nullable=False))

    racha_antes: int = Field(default=0, ge=0)
    racha_resultante: int = Field(default=0, ge=0)
    escudo_usado: bool = Field(default=False)

    # Bonus de día perfecto. No incluye el XP de cada hábito, que se otorga al registrar.
    xp_bonus: int = Field(default=0, ge=0)
    coins_otorgadas: int = Field(default=0, ge=0)

    # Un día en modo descanso se cierra igual —la fila tiene que existir para que el
    # backlog no lo reprocese— pero con HP y racha congelados (DECISIONS.md §2.6).
    en_descanso: bool = Field(default=False)

    cerrado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    @property
    def dia_perfecto(self) -> bool:
        return self.habitos_programados > 0 and self.habitos_cumplidos >= self.habitos_programados
