"""Contratos de la validación por pares (Fase 3).

`EvidenciaAJuzgar` no lleva el nombre de quien votó ni el recuento parcial. Lo primero,
porque el jurado es anónimo hacia fuera; lo segundo, porque enseñar "ya lleva un voto a
favor" convierte el segundo voto en un trámite: quien llega después vota lo que ya vio.
"""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import EvidenceType, VotoJurado
from app.schemas.user import UserPublic


class EvidenciaAJuzgar(BaseModel):
    habit_log_id: int
    autor: UserPublic
    habito: str
    criterio_exito: str
    fecha_local: date
    registrado_en: datetime
    # Cuándo deja de esperar voto y se aprueba sola: la pantalla lo necesita para explicar
    # por qué una evidencia desapareció de la cola sin que nadie la juzgara.
    caduca_en: datetime
    tipo_evidencia: EvidenceType
    evidencia_texto: str | None
    evidencia_url: str | None
    nota: str | None


class ColaJurado(BaseModel):
    activo: bool
    pendientes: int
    items: list[EvidenciaAJuzgar]


class EmitirVoto(BaseModel):
    voto: VotoJurado
    # Obligatorio para el "no válida"; lo exige el servicio y no el schema porque es una
    # regla de producto y su incumplimiento merece un mensaje, no un 422 genérico.
    motivo: str | None = Field(default=None, max_length=280)


class ResultadoVoto(BaseModel):
    habit_log_id: int
    resuelta: bool
    veredicto: str | None


class ActivarJurado(BaseModel):
    activo: bool
