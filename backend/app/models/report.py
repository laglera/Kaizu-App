"""Reporte de una evidencia por otra persona (DECISIONS.md §6.3).

Desde el momento en que la evidencia se comparte con alguien —el compañero, en Fase 2—
esto es una plataforma de subida de imágenes entre usuarios, y una plataforma así
necesita un camino para decir "esto no debería estar aquí" que no sea escribir un correo.

El reporte es distinto de la detección de trampas: una foto puede demostrar el hábito
perfectamente y aun así ser contenido que nadie debería recibir.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Index, Integer, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import ReportReason, ReportStatus

if TYPE_CHECKING:  # pragma: no cover
    from app.models.habit_log import HabitLog


class EvidenceReport(SQLModel, table=True):
    __tablename__ = "evidence_report"
    __table_args__ = (
        # Reportar dos veces lo mismo no hace la cola más urgente, solo más larga.
        UniqueConstraint("habit_log_id", "reportante_id", name="uq_report_log_reportante"),
        Index("ix_evidence_report_estado", "estado"),
    )

    id: int | None = Field(default=None, primary_key=True)
    habit_log_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit_log.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # SET NULL y no CASCADE: si quien reportó borra su cuenta, el reporte sigue en la cola.
    # Un contenido que había que revisar no deja de haberlo porque el denunciante se vaya.
    reportante_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL"), index=True),
    )

    motivo: ReportReason = Field(sa_column=Column(StrEnumType(ReportReason, 32), nullable=False))
    comentario: str | None = Field(default=None, max_length=280)

    estado: ReportStatus = Field(
        default=ReportStatus.ABIERTO,
        sa_column=Column(StrEnumType(ReportStatus, 24), nullable=False),
    )
    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    resuelto_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    resuelto_por_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )

    log: "HabitLog" = Relationship(back_populates="reportes")
