"""Contratos de la suscripción premium (Fase 5)."""

from datetime import datetime

from pydantic import BaseModel

from app.models.enums import EstadoSuscripcion, PlanPremium, TemaInterfaz


class BeneficioOut(BaseModel):
    codigo: str
    titulo: str
    descripcion: str


class RechazadoOut(BaseModel):
    """Lo que no se vende, con el motivo.

    Viaja a la interfaz igual que los beneficios: la lista de lo que premium *no* hace es
    parte de la oferta, no una nota al pie (ADR-029).
    """

    titulo: str
    motivo: str


class SuscripcionOut(BaseModel):
    estado: EstadoSuscripcion
    plan: PlanPremium | None
    periodo_fin: datetime | None
    cancelar_al_final: bool


class PremiumOut(BaseModel):
    """Todo lo que la pantalla de premium necesita, en una sola consulta."""

    premium: bool
    suscripcion: SuscripcionOut | None
    beneficios: list[BeneficioOut]
    no_incluido: list[RechazadoOut]
    tema: TemaInterfaz
    temas: list[TemaInterfaz]


class TemaIn(BaseModel):
    tema: TemaInterfaz
