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


class PrecioOut(BaseModel):
    """Un precio, tal como lo devuelve Stripe. Kaizu no guarda importes (ADR-030)."""

    plan: PlanPremium
    importe_centimos: int
    moneda: str


class AltaIn(BaseModel):
    plan: PlanPremium


class EnlaceOut(BaseModel):
    """Una URL alojada de Stripe. Siempre se navega a ella, nunca se incrusta."""

    url: str


class FacturaOut(BaseModel):
    """Una factura. El PDF lo aloja Stripe: `url` es suya, no nuestra."""

    id: str
    fecha: datetime
    importe_centimos: int
    moneda: str
    pagada: bool
    url: str | None


class RenovacionIn(BaseModel):
    renovar: bool


class SuscripcionOut(BaseModel):
    estado: EstadoSuscripcion
    plan: PlanPremium | None
    periodo_fin: datetime | None
    cancelar_al_final: bool


class PremiumOut(BaseModel):
    """Todo lo que la pantalla de premium necesita, en una sola consulta."""

    # Si la pasarela está configurada en este servidor. Sin claves de Stripe no hay nada
    # que comprar y la pantalla lo dice, en lugar de ofrecer un botón que no lleva a nada.
    disponible: bool
    premium: bool
    suscripcion: SuscripcionOut | None
    precios: list[PrecioOut]
    beneficios: list[BeneficioOut]
    no_incluido: list[RechazadoOut]
    tema: TemaInterfaz
    temas: list[TemaInterfaz]


class TemaIn(BaseModel):
    tema: TemaInterfaz


class ConversionOut(BaseModel):
    """El embudo de free a premium (Fase 5, tarea 4). Solo para administración."""

    ventana_dias: int
    usuarios: int
    verificados: int
    activos: int
    premium: int
    tasa_sobre_usuarios: float
    tasa_sobre_activos: float
    por_plan: dict[str, int]
    altas: int
    bajas: int
    cancelaciones_pendientes: int
    impagadas: int
