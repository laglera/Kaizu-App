"""Registro de un hábito completado: la evidencia y lo que se otorgó por ella.

Un log por hábito y día local, garantizado por el índice único `(habit_id, fecha_local)`.
La restricción es de base de datos y no una comprobación en el servicio a propósito: dos
peticiones simultáneas —el doble toque en el móvil es el caso normal, no el raro— pasan
las dos por el `SELECT` antes de que ninguna haga `INSERT`, y solo el índice las separa.

**`fecha_local` es la clave de todo el juego.** El instante UTC se guarda también, pero es
la fecha local del usuario la que decide a qué día pertenece la evidencia, la que compara
el cierre de día y la que hace que registrar la lectura a la 01:30 cuente como "anoche"
(corte a las 04:00, DECISIONS.md §3).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Column, Date, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import EvidenceType, LogStatus, ModerationFlag, VeredictoIA

if TYPE_CHECKING:  # pragma: no cover
    from app.models.reaction import Reaction
    from app.models.report import EvidenceReport


class HabitLog(SQLModel, table=True):
    __tablename__ = "habit_log"
    __table_args__ = (
        UniqueConstraint("habit_id", "fecha_local", name="uq_habit_log_habit_fecha"),
        # El cierre de día pregunta siempre lo mismo: "logs de este usuario en este día".
        Index("ix_habit_log_user_fecha", "user_id", "fecha_local"),
        # La cola de moderación filtra por estado; sin índice recorrería todo el histórico.
        Index("ix_habit_log_estado", "estado"),
        # Búsqueda de evidencia reutilizada por huella perceptual.
        Index("ix_habit_log_evidencia_hash", "evidencia_hash"),
    )

    id: int | None = Field(default=None, primary_key=True)
    habit_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # Denormalizado desde `habit.user_id`: el cierre de día y la boleta consultan por
    # usuario y fecha, y sin esta columna cada consulta necesitaría un JOIN con `habit`
    # solo para saber de quién es la fila.
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    fecha_local: date = Field(sa_column=Column(Date, nullable=False))
    registrado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    # --- Evidencia ---
    tipo_evidencia: EvidenceType = Field(
        sa_column=Column(StrEnumType(EvidenceType, 16), nullable=False)
    )
    # Clave del objeto en el bucket, nunca una URL: se firma en cada lectura (ADR-003).
    evidencia_key: str | None = Field(default=None, max_length=255)
    evidencia_texto: str | None = Field(default=None, max_length=1000)
    # pHash perceptual de 64 bits en hexadecimal. Se calcula en la subida aunque la
    # detección de reutilización sea de Fase 3: cuando llegue, la evidencia de hoy ya se
    # habrá borrado por retención y no habría contra qué comparar (DECISIONS.md §4.4).
    evidencia_hash: str | None = Field(default=None, sa_column=Column(String(16)))
    # "35" minutos, "20" páginas: lo que suma la boleta de 30 días.
    valor_metrica: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))
    nota: str | None = Field(default=None, max_length=280)

    # --- Estado y moderación ---
    estado: LogStatus = Field(
        default=LogStatus.APROBADO, sa_column=Column(StrEnumType(LogStatus, 16), nullable=False)
    )
    motivo_revision: ModerationFlag = Field(
        default=ModerationFlag.NINGUNA,
        sa_column=Column(StrEnumType(ModerationFlag, 16), nullable=False),
    )
    moderado_por_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )
    moderado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    nota_moderacion: str | None = Field(default=None, max_length=280)

    # --- Verificación de plausibilidad (Fase 4, ADR-026) ---
    # Qué opinó el modelo de visión y por qué. Se guarda el motivo, no solo el veredicto:
    # quien revisa después necesita saber qué se vio raro, y "dudosa" a secas no ayuda a
    # nadie a decidir. `NO_EVALUADA` es el estado normal de casi todo.
    ia_veredicto: VeredictoIA = Field(
        default=VeredictoIA.NO_EVALUADA,
        sa_column=Column(StrEnumType(VeredictoIA, 16), nullable=False),
    )
    ia_motivo: str | None = Field(default=None, max_length=280)
    ia_revisada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    # --- Recompensa ---
    # Se guarda lo otorgado, no se recalcula: el XP depende de la racha que había en ese
    # momento y de la dificultad que tenía el hábito entonces. Recalcularlo meses después,
    # con el hábito ya editado, daría otra cifra y la boleta dejaría de cuadrar.
    xp_otorgado: int = Field(default=0, ge=0)

    # La evidencia multimedia se borra a los 90 días (ADR-007) pero la fila sobrevive: es
    # lo que mantiene el histórico y las métricas agregadas.
    evidencia_purgada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    reacciones: list["Reaction"] = Relationship(
        back_populates="log",
        cascade_delete=True,
        sa_relationship_kwargs={"lazy": "selectin"},
    )
    reportes: list["EvidenceReport"] = Relationship(back_populates="log", cascade_delete=True)

    @property
    def cuenta_como_cumplido(self) -> bool:
        """Cumple el hábito todo lo que no esté rechazado, revisión pendiente incluida.

        La alternativa —que solo cuente lo aprobado— haría que una foto marcada por
        sospecha restase HP antes de que nadie la mirase. La cola de moderación existe
        para proteger a los demás de la evidencia falsa, no para castigar por adelantado
        al que da un falso positivo, y en el MVP el único detector automático es la
        coincidencia de pHash: la foto legítima repetida del mismo rincón del gimnasio
        entra en esa cola con toda naturalidad.

        Si un administrador la rechaza después, se revoca el XP y se avisa. Un día ya
        cerrado no se recalcula (ver `services/moderation.py`).
        """
        return self.estado is not LogStatus.RECHAZADO

    @property
    def tiene_media(self) -> bool:
        return self.evidencia_key is not None and self.evidencia_purgada_en is None
