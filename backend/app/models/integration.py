"""Cuentas de servicios externos conectadas y lo que se importa de ellas (Fase 4, tarea 2).

Dos tablas con propósitos distintos:

- **`integration_account`** guarda la conexión: los tokens de OAuth —cifrados, ver
  `core/crypto.py`— y cuándo se sincronizó por última vez. Una fila por persona y
  proveedor.
- **`external_activity`** guarda lo que se ha traído: una carrera, un paseo, una sesión.
  Se conserva aunque no case con ningún hábito, y ese es el punto: sin ella, "por qué mi
  carrera de ayer no cuenta" no tiene respuesta posible, y la única forma de averiguarlo
  sería volver a pedirle a Strava un histórico que a lo mejor ya no está.

**Lo que no se guarda**: el GPS. Strava entrega el recorrido completo de cada actividad y
Kaizu no tiene ninguna razón para saber por dónde corre nadie. Se guardan duración,
distancia y deporte, que es lo único que hace falta para decidir si un hábito se cumplió
(ADR-024, y el principio de minimización del art. 5 del RGPD).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Column, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import EstadoIntegracion, IntegrationProvider


class IntegrationAccount(SQLModel, table=True):
    __tablename__ = "integration_account"
    __table_args__ = (
        # Una conexión por persona y proveedor. Es la restricción que hace idempotente
        # volver a autorizar: reconectar actualiza la fila en vez de crear una segunda.
        UniqueConstraint("user_id", "proveedor", name="uq_integration_user_proveedor"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    proveedor: IntegrationProvider = Field(
        sa_column=Column(StrEnumType(IntegrationProvider, 16), nullable=False)
    )

    # Identificador de la persona en el servicio externo. Sirve para reconocerla si vuelve
    # a autorizar con otra cuenta, caso en el que lo importado antes ya no es suyo.
    cuenta_externa_id: str = Field(sa_column=Column(String(64), nullable=False))

    # Cifrados con Fernet, nunca en claro: un access token de Strava abre el historial
    # deportivo completo de una persona. El texto cifrado ocupa bastante más que el
    # original, de ahí el ancho.
    access_token_cifrado: str = Field(sa_column=Column(String(512), nullable=False))
    refresh_token_cifrado: str = Field(sa_column=Column(String(512), nullable=False))
    expira_en: datetime = Field(sa_column=Column(TZDateTime, nullable=False))
    # Los permisos que concedió, tal cual los devuelve el proveedor. Se guardan para poder
    # detectar que alguien autorizó menos de lo necesario en vez de descubrirlo con un 403
    # en la primera sincronización.
    scope: str | None = Field(default=None, max_length=200)

    estado: EstadoIntegracion = Field(
        default=EstadoIntegracion.CONECTADA,
        sa_column=Column(StrEnumType(EstadoIntegracion, 16), nullable=False),
    )
    conectada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    ultima_sync_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Hasta dónde se trajo el histórico: la siguiente sincronización pide solo lo posterior.
    # Sin esta marca, cada pasada recorrería la vida deportiva entera del usuario.
    sincronizado_hasta: datetime | None = Field(default=None, sa_column=Column(TZDateTime))


class ExternalActivity(SQLModel, table=True):
    __tablename__ = "external_activity"
    __table_args__ = (
        # La misma actividad no se importa dos veces aunque las ventanas de sincronización
        # se solapen, que es lo normal: se pide con margen a propósito.
        UniqueConstraint("proveedor", "externa_id", name="uq_external_activity_proveedor_externa"),
        Index("ix_external_activity_user_fecha", "user_id", "fecha_local"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    proveedor: IntegrationProvider = Field(
        sa_column=Column(StrEnumType(IntegrationProvider, 16), nullable=False)
    )
    externa_id: str = Field(sa_column=Column(String(64), nullable=False))

    nombre: str = Field(max_length=120)
    # "Run", "Ride", "Walk"…, tal como lo nombra el proveedor. Sin traducir a un catálogo
    # propio: la lista de deportes de Strava cambia sola, y un mapeo incompleto convertiría
    # un deporte nuevo en una actividad sin tipo en vez de en una etiqueta desconocida.
    deporte: str = Field(sa_column=Column(String(40), nullable=False, index=True))

    comienzo: datetime = Field(sa_column=Column(TZDateTime, nullable=False))
    # La fecha *local del usuario*, calculada al importar. Es la que decide a qué día de
    # juego pertenece la actividad, igual que en `habit_log`: una carrera a las 23:30 en
    # Madrid es del día que allí acaba, no del día UTC.
    fecha_local: date = Field(index=True)

    duracion_segundos: int = Field(ge=0)
    distancia_metros: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))

    # El registro que esta actividad generó, si generó alguno. SET NULL y no CASCADE:
    # deshacer el registro del día no puede borrar la prueba de que la actividad existió,
    # o la siguiente sincronización volvería a crearlo.
    habit_log_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("habit_log.id", ondelete="SET NULL")),
    )
    importada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )

    @property
    def duracion_minutos(self) -> Decimal:
        return (Decimal(self.duracion_segundos) / Decimal(60)).quantize(Decimal("0.01"))

    @property
    def distancia_km(self) -> Decimal | None:
        if self.distancia_metros is None:
            return None
        return (self.distancia_metros / Decimal(1000)).quantize(Decimal("0.01"))
