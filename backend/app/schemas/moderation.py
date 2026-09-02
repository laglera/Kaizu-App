"""Contratos de los reportes y del panel de moderación."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    EvidenceType,
    LogStatus,
    ModerationFlag,
    ReportReason,
    ReportStatus,
    VeredictoIA,
)


class ReporteCreate(BaseModel):
    motivo: ReportReason
    comentario: str | None = Field(default=None, max_length=280)


class ReporteOut(BaseModel):
    id: int
    habit_log_id: int
    motivo: ReportReason
    comentario: str | None
    estado: ReportStatus
    creado_en: datetime


class EnColaOut(BaseModel):
    """Una evidencia pendiente de revisar, con el contexto para poder decidir.

    Lleva el nombre del hábito y su criterio de éxito porque sin ellos la decisión es
    imposible: una foto de una taza puede ser evidencia perfecta de "desayunar sin
    pantallas" y no demostrar nada de "correr 5 km".
    """

    log_id: int
    usuario: str
    habito: str
    criterio_exito: str
    fecha_local: date
    registrado_en: datetime
    tipo_evidencia: EvidenceType
    estado: LogStatus
    motivo_revision: ModerationFlag
    evidencia_url: str | None
    evidencia_texto: str | None
    nota: str | None
    # Lo que opinó el verificador de plausibilidad, si opinó (Fase 4). El motivo viaja al
    # panel porque es lo que convierte "la IA la marcó" en algo sobre lo que una persona
    # puede decidir; la decisión sigue siendo suya (ADR-026).
    ia_veredicto: VeredictoIA
    ia_motivo: str | None
    reportes: list[ReporteOut]


class ColaOut(BaseModel):
    pendientes: int
    items: list[EnColaOut]


class DecisionModeracion(BaseModel):
    nota: str | None = Field(
        default=None,
        max_length=280,
        description="Se le muestra al autor cuando la evidencia se retira",
    )


class SuspensionRequest(BaseModel):
    motivo: str = Field(min_length=5, max_length=280)
