"""Contratos de las integraciones con servicios de actividad (Fase 4, tarea 2)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import EstadoIntegracion, IntegrationProvider, MetricaExterna


class ActividadOut(BaseModel):
    """Una actividad importada. Sin recorrido ni coordenadas: no se guardan (ADR-024)."""

    id: int
    proveedor: IntegrationProvider
    nombre: str
    deporte: str
    comienzo: datetime
    fecha_local: date
    duracion_minutos: Decimal
    distancia_km: Decimal | None
    # El registro que generó, si generó alguno. `None` significa que la actividad no
    # casaba con ningún hábito o que llegó cuando su día ya estaba cerrado, y la pantalla
    # lo dice: sin esto, "por qué mi carrera no cuenta" no tiene respuesta.
    habit_log_id: int | None


class ConexionOut(BaseModel):
    proveedor: IntegrationProvider
    estado: EstadoIntegracion
    cuenta_externa_id: str
    conectada_en: datetime
    ultima_sync_en: datetime | None


class IntegracionesOut(BaseModel):
    """El estado de la pantalla de conexiones.

    `disponible` es `False` cuando el servidor no tiene configuradas las credenciales del
    proveedor o la clave de cifrado. La interfaz lo usa para explicar por qué no hay nada
    que conectar, en vez de enseñar un botón que siempre falla.
    """

    disponible: bool
    conexion: ConexionOut | None
    actividades: list[ActividadOut]


class AutorizacionOut(BaseModel):
    url: str


class CallbackIn(BaseModel):
    code: str = Field(min_length=1, max_length=200)
    # Firmado por nosotros y con el id del usuario dentro: es lo que impide que el código
    # de una cuenta de Strava se canjee contra la sesión de otra persona.
    state: str = Field(min_length=1, max_length=2000)


class SincronizacionOut(BaseModel):
    """Lo que ha pasado al sincronizar, en cifras que la pantalla pueda contar."""

    actividades: int
    registros_creados: int


class VerificacionIn(BaseModel):
    """Cómo se da por cumplido un hábito con una actividad importada."""

    # Vacío = cualquier deporte. Se guarda tal como lo nombra el proveedor ("Run").
    deporte: str | None = Field(default=None, max_length=40)
    metrica: MetricaExterna
    minimo: Decimal = Field(gt=0, le=Decimal(10000))
