"""Suscripciones a notificaciones push (Fase 3, tarea 7).

Una fila por navegador, no por persona: alguien con el móvil y el portátil tiene dos, y
las dos tienen que recibir el aviso. El `endpoint` que da el navegador es la identidad —
es único de verdad y lo emite el servicio de push, no nosotros—, de ahí que sea la clave
única en vez de un par (usuario, dispositivo) que tendríamos que inventar.

**Las claves que se guardan aquí no son secretos nuestros sino del navegador**: `p256dh` y
`auth` son las que cifran el contenido del aviso de extremo a extremo, y sin ellas el
servicio de push solo puede entregar un sobre que no sabe abrir. Es lo que permite mandar
"tu clan espera tu voto" sin que el intermediario lo lea.
"""

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String, Text
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class PushSubscription(SQLModel, table=True):
    __tablename__ = "push_subscription"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    # URL del servicio de push del navegador. Larga —las de Chrome pasan de 200
    # caracteres— y única: reinstalar la app da una nueva y la vieja deja de existir.
    endpoint: str = Field(sa_column=Column(Text, unique=True, nullable=False))
    p256dh: str = Field(sa_column=Column(String(255), nullable=False))
    auth: str = Field(sa_column=Column(String(255), nullable=False))

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    # Cuándo se entregó algo por última vez. No es telemetría: es lo que permite distinguir
    # una suscripción viva de una que lleva meses fallando antes de purgarla.
    ultimo_envio_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
