"""Boleta compartida: una foto fija de treinta días, con enlace público (Fase 3, tarea 6).

Es la única superficie de todo Kaizu que se puede ver **sin sesión**, así que su diseño
es sobre todo un diseño de privacidad.

**Se comparte una copia, no una consulta.** La fila guarda el resultado ya calculado en
el momento de pulsar el botón, no una referencia al usuario. Un enlace que consultase en
vivo iría enseñando cada día lo que la persona hace hoy, cuando lo que decidió compartir
fue cómo le había ido ese mes: compartir una vez no puede convertirse en publicar para
siempre.

**Solo agregados, jamás evidencia.** En el snapshot hay porcentajes, rachas y niveles. No
hay fotos, ni vídeos, ni los nombres de los hábitos —"desintoxicación de pantallas a las
3 de la mañana" dice más de alguien de lo que espera— ni el correo ni nada que permita
escribir a esa persona.

**Se puede retirar.** `revocada_en` apaga el enlace sin borrar la fila, porque las redes
sociales cachean las miniaturas y hay que poder responder "esto ya no está" con un 404
propio en vez de con una fila que desaparece.
"""

from datetime import datetime

from sqlalchemy import JSON, Column, ForeignKey, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class SharedCard(SQLModel, table=True):
    __tablename__ = "shared_card"

    id: int | None = Field(default=None, primary_key=True)
    # `SET NULL` y no `CASCADE`: quien borra su cuenta deja de estar vinculado al enlace,
    # pero la fila sobrevive lo justo para que el enlace responda 404 en vez de 500.
    user_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL"), index=True),
    )

    # Opaco y aleatorio, no un id correlativo: con `/b/1`, `/b/2`, `/b/3` cualquiera
    # recorre las boletas de todo el mundo. Aquí sí viaja en claro —es la URL— y por eso
    # tiene la entropía de un token de sesión.
    slug: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))

    # El resultado congelado. JSON y no columnas: es una foto fija que nadie consulta por
    # campos, y darle esquema obligaría a migrar la tabla cada vez que la tarjeta cambie
    # de contenido.
    datos: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    revocada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def activa(self) -> bool:
        return self.revocada_en is None
