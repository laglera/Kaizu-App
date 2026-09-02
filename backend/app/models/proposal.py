"""Hábitos que propone la comunidad para el catálogo (Fase 4, tarea 5).

Una propuesta **no es una plantilla**: es una solicitud con un autor, unos votos y un
estado. Se convierte en `HabitTemplate` solo si un administrador la aprueba, y entonces
son dos filas distintas —la propuesta con su historia y la plantilla que vive en el
catálogo—, no una que cambia de tipo. Así el catálogo sigue conteniendo únicamente lo que
alguien ha revisado, y la propuesta rechazada conserva por qué lo fue.

**Los votos no se guardan como contador**: se cuentan sobre `proposal_vote`, por la misma
razón que el resto del estado derivado de la Fase 3
([ADR-019](../../../ARCHITECTURE.md)) — un contador hay que corregirlo desde todos los
sitios que quitan un voto, y el primero que se olvide deja una cifra que miente. La
excepción es `HabitTemplate.votos`, donde el recuento se congela al aprobar: eso ya no es
estado derivado sino el histórico de con cuántos apoyos entró al catálogo.
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import (
    Difficulty,
    EstadoPropuesta,
    EvidenceType,
    HabitCategory,
)

if TYPE_CHECKING:  # pragma: no cover
    pass


class HabitProposal(SQLModel, table=True):
    __tablename__ = "habit_proposal"
    __table_args__ = (Index("ix_habit_proposal_estado", "estado"),)

    id: int | None = Field(default=None, primary_key=True)
    # SET NULL: quien borra su cuenta no se lleva por delante una propuesta que ya han
    # votado cincuenta personas. La propuesta se queda sin autor visible, que es lo que
    # corresponde, y sigue en la cola.
    autor_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL"), index=True),
    )

    nombre: str = Field(max_length=80)
    descripcion: str = Field(max_length=280)
    categoria: HabitCategory = Field(
        sa_column=Column(StrEnumType(HabitCategory, 24), nullable=False, index=True)
    )
    criterio_exito: str = Field(max_length=200)
    tipo_evidencia: EvidenceType = Field(
        sa_column=Column(StrEnumType(EvidenceType, 16), nullable=False)
    )
    dificultad: Difficulty = Field(
        default=Difficulty.MEDIO, sa_column=Column(StrEnumType(Difficulty, 16), nullable=False)
    )
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    meta_metrica: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))

    estado: EstadoPropuesta = Field(
        default=EstadoPropuesta.ABIERTA,
        sa_column=Column(StrEnumType(EstadoPropuesta, 16), nullable=False),
    )
    # Por qué se rechazó. Se le enseña a su autor: un "no" sin motivo es la forma más
    # rápida de que nadie vuelva a proponer nada.
    motivo_resolucion: str | None = Field(default=None, max_length=280)
    resuelta_por_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )
    resuelta_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # La plantilla que salió de aquí, si salió alguna.
    template_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("habit_template.id", ondelete="SET NULL")),
    )

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    # Nombre normalizado —minúsculas, sin acentos— con el que se detectan los duplicados.
    # Se guarda calculado en lugar de normalizar en cada consulta: es lo que permite que
    # la comprobación use el índice en vez de recorrer la tabla.
    nombre_normalizado: str = Field(sa_column=Column(String(80), nullable=False, index=True))


class ProposalVote(SQLModel, table=True):
    __tablename__ = "proposal_vote"
    __table_args__ = (
        # Una persona, un voto. La restricción es de base de datos y no una comprobación
        # en el servicio: el doble toque en el móvil es el caso normal, no el raro.
        UniqueConstraint("proposal_id", "user_id", name="uq_proposal_vote_proposal_user"),
    )

    id: int | None = Field(default=None, primary_key=True)
    proposal_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("habit_proposal.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
