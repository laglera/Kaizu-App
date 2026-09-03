"""Los avisos que ya ha procesado la pasarela (Fase 5, tarea 2).

Una tabla con una columna útil y una restricción única, y esa restricción es la función
entera: **Stripe reintenta**. Si su primer intento se pierde por un despliegue a mitad, un
timeout o un 500, vuelve a mandar el mismo aviso —el mismo `evt_...`— durante tres días. Un
webhook sin memoria trataría el reintento como un hecho nuevo.

Para un aviso de suscripción eso hoy sería inofensivo, porque escribir dos veces el mismo
estado deja la fila igual. Pero es inofensivo por accidente: en cuanto un aviso haga algo
que se acumule —conceder un mes, apuntar una métrica de altas, mandar un correo— el
reintento lo hará dos veces. La idempotencia se pone antes de necesitarla, no después.

Las filas se conservan: son el rastro con el que reconstruir qué le dijo la pasarela a este
servidor y en qué orden, que es lo primero que hace falta cuando alguien dice que pagó y no
tiene premium.
"""

from datetime import datetime

from sqlalchemy import Column, String
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class BillingEvent(SQLModel, table=True):
    __tablename__ = "billing_event"

    id: int | None = Field(default=None, primary_key=True)
    # El identificador del aviso en Stripe (`evt_...`). Único: es la idempotencia.
    evento_id: str = Field(sa_column=Column(String(64), unique=True, nullable=False, index=True))
    tipo: str = Field(sa_column=Column(String(64), nullable=False, index=True))
    recibido_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
