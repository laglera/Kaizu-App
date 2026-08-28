"""Contratos del registro diario: la evidencia y el estado del día en curso."""

from datetime import date, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field

from app.models.enums import EvidenceType, LogStatus, ModerationFlag


class HabitLogOut(BaseModel):
    id: int
    habit_id: int
    fecha_local: date
    registrado_en: datetime
    tipo_evidencia: EvidenceType
    estado: LogStatus
    motivo_revision: ModerationFlag
    evidencia_texto: str | None
    # URL firmada de vida corta, generada en cada lectura. Nunca la clave del objeto.
    evidencia_url: str | None
    evidencia_purgada: bool
    valor_metrica: Decimal | None
    nota: str | None
    xp_otorgado: int
    aplausos: int
    # Si *quien pregunta* ya aplaudió: sin este campo la interfaz no puede pintar el botón
    # en su estado correcto sin pedir aparte la lista de reacciones.
    he_aplaudido: bool = False

    @classmethod
    def desde_modelo(
        cls, log, evidencia_url: str | None = None, he_aplaudido: bool = False
    ) -> Self:  # noqa: ANN001
        return cls(
            id=log.id,
            habit_id=log.habit_id,
            fecha_local=log.fecha_local,
            registrado_en=log.registrado_en,
            tipo_evidencia=log.tipo_evidencia,
            estado=log.estado,
            motivo_revision=log.motivo_revision,
            evidencia_texto=log.evidencia_texto,
            evidencia_url=evidencia_url,
            evidencia_purgada=log.evidencia_purgada_en is not None,
            valor_metrica=log.valor_metrica,
            nota=log.nota,
            xp_otorgado=log.xp_otorgado,
            aplausos=len(log.reacciones),
            he_aplaudido=he_aplaudido,
        )


class HabitDelDia(BaseModel):
    """Un hábito programado hoy, con su registro si ya se hizo.

    Se envían juntos y no en dos listas que la interfaz tenga que cruzar: la pantalla
    principal los muestra como una sola cosa, y cruzarlos en el cliente es un `find` por
    cada tarjeta más una forma de equivocarse.
    """

    habit_id: int
    nombre: str
    criterio_exito: str
    tipo_evidencia: EvidenceType
    dificultad: str
    metrica_nombre: str | None
    metrica_unidad: str | None
    log: HabitLogOut | None


class ResumenHoyOut(BaseModel):
    fecha: date
    programados: int
    cumplidos: int
    pendientes: int
    dia_completo: bool
    # Lo que pasaría si el día terminase ahora, y lo que pasaría completándolo. El segundo
    # es el que convierte el panel en un motivo para actuar.
    delta_hp_previsto: Decimal
    delta_hp_si_completo: Decimal


class DiaOut(BaseModel):
    """La pantalla principal entera en una sola respuesta."""

    resumen: ResumenHoyOut
    habitos: list[HabitDelDia]


class LogCreate(BaseModel):
    """Evidencia de texto o sin fichero. La foto y el vídeo van como `multipart`."""

    texto: str | None = Field(default=None, max_length=1000)
    valor_metrica: Decimal | None = Field(default=None, ge=0, le=99999)
    nota: str | None = Field(default=None, max_length=280)
