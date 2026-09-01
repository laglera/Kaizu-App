"""Mensajes dentro del clan (Fase 3, tarea 8).

El PROJECT.md marca esta tarea como opcional —"evaluar complejidad vs valor"— y la
evaluación está en el alcance de lo que hay aquí: **es un tablón, no una mensajería**.
Sin conversaciones privadas, sin adjuntos, sin responder a un mensaje concreto, sin
edición y sin tiempo real. Un chat completo dentro de un grupo de seis personas que
comparten fotos personales trae moderación de mensajería privada, historial que exportar
en un RGPD y una superficie de acoso que el resto del producto se ha cuidado de no abrir.

Lo que sí resuelve: que alguien pueda decir "hoy no puedo, me he lesionado" sin que sus
compañeros lo lean como un abandono. Ese mensaje es el que evita que un clan se rompa, y
para eso basta un tablón.

**Se borra con el clan.** `ON DELETE CASCADE` desde `clan`: cuando un clan se disuelve,
sus mensajes no tienen dónde leerse ni quién los pueda ver, y conservarlos sería guardar
conversaciones privadas sin ningún sitio donde enseñarlas.
"""

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Index, Integer, Text
from sqlmodel import Field, SQLModel

from app.db.types import TZDateTime, utcnow


class ClanMessage(SQLModel, table=True):
    __tablename__ = "clan_message"
    __table_args__ = (
        # La pantalla pregunta siempre lo mismo: los últimos mensajes de este clan.
        Index("ix_clan_message_clan_creado", "clan_id", "creado_en"),
    )

    id: int | None = Field(default=None, primary_key=True)
    clan_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("clan.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # `SET NULL` y no `CASCADE`: quien borra su cuenta desaparece del mensaje, pero el hilo
    # sobrevive. Borrar la mitad de una conversación deja a los demás leyendo respuestas a
    # preguntas que ya no están.
    autor_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL"), index=True),
    )

    texto: str = Field(sa_column=Column(Text, nullable=False))

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    # Borrado suave: el autor puede retirar lo que dijo, y el hueco se enseña como
    # "mensaje retirado" en vez de desaparecer. Una conversación con agujeros silenciosos
    # se lee peor que una con huecos explicados.
    borrado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def visible(self) -> bool:
        return self.borrado_en is None
