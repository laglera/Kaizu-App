"""Contratos de las notificaciones push (Fase 3)."""

from pydantic import BaseModel, Field


class ClavePublicaOut(BaseModel):
    """La clave que el navegador necesita para suscribirse. Es pública por definición:
    va incrustada en el JavaScript de cualquiera que abra la aplicación."""

    activo: bool
    clave_publica: str


class SuscribirPush(BaseModel):
    # El endpoint que da el navegador. Los de Chrome pasan de 200 caracteres, así que el
    # límite es generoso a propósito.
    endpoint: str = Field(min_length=10, max_length=2000)
    p256dh: str = Field(min_length=10, max_length=255)
    auth: str = Field(min_length=5, max_length=255)


class DesuscribirPush(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)


class EstadoPushOut(BaseModel):
    activo: bool
    suscripciones: int
