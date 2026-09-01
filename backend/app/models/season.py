"""Temporadas y divisiones: la competición semanal del clan-menos-el-clan (Fase 3).

**Se compite por XP de la semana, no por XP total.** El acumulado premia a quien lleva
más tiempo jugando y no a quien lo está haciendo bien ahora; una clasificación que no
puede cambiar no es una competición, es un museo.

**La división no guarda el XP en vivo.** Se calcula al leerla, sumando lo que ya está en
`habit_log.xp_otorgado` y `day_close.xp_bonus` dentro de las fechas de la temporada. La
alternativa —un contador que se incrementa cada vez que alguien gana XP— tendría que
tocarse desde los cinco sitios que hoy suman o restan XP, incluidos los dos que lo
revocan al rechazar evidencia; el primero que se olvidara dejaría una clasificación que
premia trampas ya retiradas. Lo que sí se congela es el XP **final**, al cerrar: eso es
histórico y no debe cambiar nunca más.

**Sin premio en metálico, solo estatus** (PROJECT.md §7). Subir de división no da coins ni
ventajas de juego. En cuanto la clasificación reparta algo con valor, la presión por
hacer trampa deja de ser teórica y el jurado de la tarea 2 pasa a ser un tribunal.
"""

from datetime import date, datetime

from sqlalchemy import Column, Date, ForeignKey, Index, Integer, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import Division, MovimientoDivision


class Season(SQLModel, table=True):
    __tablename__ = "season"
    __table_args__ = (UniqueConstraint("numero", name="uq_season_numero"),)

    id: int | None = Field(default=None, primary_key=True)
    # Correlativo y estable: es lo que se enseña ("Temporada 7") y lo que ordena sin
    # depender de comparar fechas.
    numero: int = Field(index=True)

    # Lunes a domingo en UTC. La temporada no es local a cada usuario, a diferencia del
    # día de juego: si cada uno cerrara la semana en su huso, dos personas de la misma
    # división competirían en ventanas distintas y la clasificación no significaría nada.
    inicio: date = Field(sa_column=Column(Date, nullable=False, index=True))
    fin: date = Field(sa_column=Column(Date, nullable=False))

    cerrada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def abierta(self) -> bool:
        return self.cerrada_en is None


class SeasonEntry(SQLModel, table=True):
    __tablename__ = "season_entry"
    __table_args__ = (
        UniqueConstraint("season_id", "user_id", name="uq_season_entry_season_user"),
        # La clasificación pregunta siempre lo mismo: "quién está en esta división de esta
        # temporada".
        Index("ix_season_entry_season_division", "season_id", "division"),
    )

    id: int | None = Field(default=None, primary_key=True)
    season_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("season.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    division: Division = Field(
        default=Division.BRONCE,
        sa_column=Column(StrEnumType(Division, 16), nullable=False),
    )

    # Se rellenan al cerrar la temporada y no antes: mientras está abierta, el XP se
    # calcula al leer y la posición depende de quién más haya sumado esa misma hora.
    xp_final: int = Field(default=0, ge=0)
    posicion: int | None = Field(default=None)
    movimiento: MovimientoDivision | None = Field(
        default=None, sa_column=Column(StrEnumType(MovimientoDivision, 16))
    )

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
