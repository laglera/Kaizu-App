"""Lo que Kaizu necesita de un proveedor de actividad, y nada más.

Cuatro operaciones. Ninguna sabe de hábitos, de HP ni de usuarios: un proveedor traduce su
API a estas cuatro cosas y `services/integraciones.py` decide qué hacer con ellas. Es la
misma separación que hay entre `storage/client.py` y el servicio que sube evidencia.

**Las estructuras son planas y propias**, no el JSON del proveedor: si un día Strava
renombra un campo, la reparación es de una línea en su módulo y no de todo lo que consume
actividades.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol


class IntegracionError(RuntimeError):
    """Fallo hablando con el proveedor. Lo traduce el servicio, no el router."""


class CredencialesRechazadasError(IntegracionError):
    """El proveedor ya no acepta el token: caducó sin refresco posible o se revocó.

    Se distingue de un fallo cualquiera porque la respuesta es distinta: un error de red se
    reintenta en la siguiente pasada, y esto hay que contárselo a la persona para que
    vuelva a conectar.
    """


@dataclass(frozen=True, slots=True)
class Credenciales:
    """Lo que devuelve un intercambio de OAuth, ya normalizado."""

    access_token: str
    refresh_token: str
    expira_en: datetime
    cuenta_externa_id: str
    scope: str | None = None


@dataclass(frozen=True, slots=True)
class ActividadExterna:
    """Una actividad, reducida a lo que Kaizu necesita.

    Sin recorrido, sin coordenadas, sin pulsaciones: para decidir si alguien cumplió
    "correr 30 minutos" basta con el deporte, cuándo empezó y cuánto duró.
    """

    externa_id: str
    nombre: str
    deporte: str
    comienzo: datetime
    duracion_segundos: int
    distancia_metros: Decimal | None


class Proveedor(Protocol):  # pragma: no cover — contrato, no código ejecutable
    """Contrato que implementa cada servicio conectable."""

    def url_de_autorizacion(self, state: str, redirect_uri: str) -> str:
        """A dónde se manda al navegador para que la persona conceda permiso."""
        ...

    def canjear_codigo(self, code: str, redirect_uri: str) -> Credenciales:
        """El código que vuelve del proveedor, cambiado por tokens."""
        ...

    def refrescar(self, refresh_token: str) -> Credenciales: ...

    def listar_actividades(
        self, access_token: str, desde: datetime, limite: int
    ) -> list[ActividadExterna]:
        """Actividades posteriores a `desde`, de la más antigua a la más reciente."""
        ...

    def desconectar(self, access_token: str) -> None:
        """Revoca el permiso en el proveedor. Que falle no impide olvidar la conexión."""
        ...
