"""La suscripción premium de una persona (Fase 5).

Una fila por usuario, creada la primera vez que empieza un pago y conservada después
aunque se dé de baja: sin ella, quien vuelve al cabo de un año aparecería como cliente
nuevo en Stripe y se quedaría con dos identidades de cliente para la misma cuenta.

**Aquí no se guarda si alguien es premium.** Se guardan el estado que dice Stripe y hasta
cuándo está pagado el periodo; que eso sea o no premium hoy se calcula al leer
(`services/premium.es_premium`). Es la misma regla que ADR-019: un booleano guardado se
queda desfasado en el instante en que pasa la medianoche del último día pagado, y nadie
se acuerda de repasarlo.

**Ningún dato de pago vive en Kaizu**: ni tarjeta, ni IBAN, ni dirección de facturación.
Lo único que se guarda del cobro son dos identificadores opacos de Stripe (ADR-030).
"""

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import EstadoSuscripcion, PlanPremium


class Subscription(SQLModel, table=True):
    __tablename__ = "subscription"

    id: int | None = Field(default=None, primary_key=True)
    # `unique`: una persona, una suscripción. Dos filas para el mismo usuario serían dos
    # cobros a la vez, y decidir cuál manda sería una moneda al aire.
    user_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("user_account.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            index=True,
        )
    )

    # El cliente en Stripe (`cus_...`). Se conserva mientras exista la cuenta: es lo que
    # permite que quien vuelve encuentre sus facturas antiguas en el portal.
    stripe_customer_id: str = Field(sa_column=Column(String(64), nullable=False, index=True))
    # La suscripción en curso (`sub_...`). Se queda a `None` cuando termina de verdad: la
    # siguiente alta crea otra, y guardar la muerta haría que el portal abriera algo que
    # ya no existe.
    stripe_subscription_id: str | None = Field(
        default=None, sa_column=Column(String(64), unique=True)
    )

    plan: PlanPremium | None = Field(default=None, sa_column=Column(StrEnumType(PlanPremium, 16)))
    estado: EstadoSuscripcion = Field(
        default=EstadoSuscripcion.CANCELADA,
        sa_column=Column(StrEnumType(EstadoSuscripcion, 16), nullable=False, index=True),
    )

    # Hasta cuándo está pagado. Es el campo que decide si hoy hay premium, y por eso lo
    # escribe únicamente el webhook: la aplicación no adelanta fechas por su cuenta.
    periodo_fin: datetime | None = Field(default=None, sa_column=Column(TZDateTime, index=True))
    # Pidió la baja pero el periodo sigue pagado. Se enseña tal cual en la pantalla: quien
    # cancela un día 3 tiene derecho a saber que conserva el acceso hasta el 30.
    cancelar_al_final: bool = Field(default=False)

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    actualizada_en: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(TZDateTime, nullable=False, onupdate=utcnow),
    )
