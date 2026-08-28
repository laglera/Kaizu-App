"""Compañero: la pieza social mínima del MVP (DECISIONS.md §5).

No son clanes. Es una relación 1:1 por invitación con enlace, una pantalla para ver el
día del otro y una reacción. Sube a Fase 2 porque sin ninguna capa social el MVP mide la
retención de una app de hábitos con adjunto, no la del producto que se quiere validar.

**La fila es dirigida y la relación no.** Se guarda `(solicitante, invitado)` porque hay
que saber quién invitó a quién para aceptar o rechazar, pero una vez aceptada los dos
lados son simétricos: `pareja_de()` resuelve quién es el compañero desde cualquiera de
los dos. Guardar dos filas por relación obligaría a mantenerlas sincronizadas, y una de
las dos acabaría desincronizada.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import BuddyStatus


class Buddy(SQLModel, table=True):
    __tablename__ = "buddy"
    __table_args__ = (
        Index("ix_buddy_solicitante_estado", "solicitante_id", "estado"),
        Index("ix_buddy_invitado_estado", "invitado_id", "estado"),
        # Invitarse a uno mismo daría una pareja perfecta que siempre reacciona.
        CheckConstraint("solicitante_id <> invitado_id", name="ck_buddy_distintos"),
    )

    id: int | None = Field(default=None, primary_key=True)
    solicitante_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # Nulo mientras la invitación no se acepta: el enlace se genera antes de saber quién
    # lo va a abrir, que es justo lo que permite compartirlo por WhatsApp sin conocer el
    # usuario del otro.
    invitado_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="CASCADE"), index=True),
    )

    estado: BuddyStatus = Field(
        default=BuddyStatus.PENDIENTE,
        sa_column=Column(StrEnumType(BuddyStatus, 16), nullable=False),
    )

    # SHA-256 del código de invitación, nunca el código en claro: quien lea la base de
    # datos no puede aceptar invitaciones ajenas (mismo criterio que los refresh tokens).
    codigo_hash: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))
    expira_en: datetime = Field(sa_column=Column(TZDateTime, nullable=False))

    creada_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    aceptada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    terminada_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Quién la terminó: lo necesita la pantalla para decir "X ha dejado la pareja" en
    # lugar de que la relación desaparezca sin explicación.
    terminada_por_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )

    @property
    def activa(self) -> bool:
        return self.estado is BuddyStatus.ACEPTADA

    def pareja_de(self, user_id: int) -> int | None:
        """El otro miembro de la relación, visto desde uno de los dos."""
        if user_id == self.solicitante_id:
            return self.invitado_id
        if user_id == self.invitado_id:
            return self.solicitante_id
        return None

    def esta_vigente(self, ahora: datetime | None = None) -> bool:
        """Invitación pendiente y sin caducar: lo que hace que un enlace siga sirviendo."""
        return self.estado is BuddyStatus.PENDIENTE and self.expira_en > (ahora or utcnow())
