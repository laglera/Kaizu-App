"""Tokens persistidos: refresh de sesión y tokens de un solo uso.

**Nunca se guarda el token en claro.** Se guarda su SHA-256: una lectura de la base de
datos (backup filtrado, log de consulta, acceso de soporte) no puede convertirse en
sesiones ajenas ni en cambios de contraseña. El token real solo existe en el cliente y,
en el caso de los de un solo uso, en el correo enviado.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Index, Integer, String
from sqlmodel import Field, Relationship, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import TokenPurpose

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User


class RefreshToken(SQLModel, table=True):
    """Un refresh emitido. La rotación crea uno nuevo y revoca el anterior (ADR-002).

    `family_id` agrupa todos los refresh descendientes de un mismo login. Si llega un
    token ya revocado, o alguien lo robó o el cliente reintentó: en ambos casos se revoca
    la familia entera, porque no hay forma de distinguirlos y el coste de equivocarse
    hacia el lado seguro es un login extra.
    """

    __tablename__ = "refresh_token"
    __table_args__ = (Index("ix_refresh_token_user_family", "user_id", "family_id"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    token_hash: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))
    family_id: str = Field(max_length=32)
    emitido_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    expira_en: datetime = Field(sa_column=Column(TZDateTime, nullable=False))
    revocado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Diagnóstico: permite ver la cadena de rotación al investigar una revocación en masa.
    reemplazado_por: str | None = Field(default=None, max_length=64)

    user: "User" = Relationship(back_populates="refresh_tokens")

    def esta_activo(self, ahora: datetime | None = None) -> bool:
        ahora = ahora or utcnow()
        return self.revocado_en is None and self.expira_en > ahora


class OneTimeToken(SQLModel, table=True):
    """Verificación de email y restablecimiento de contraseña.

    Un solo modelo para ambos propósitos porque el ciclo de vida es idéntico —emitir,
    caducar, consumir una vez— y `proposito` ya impide usar un token de verificación
    para cambiar una contraseña.
    """

    __tablename__ = "one_time_token"
    __table_args__ = (Index("ix_one_time_token_user_proposito", "user_id", "proposito"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    proposito: TokenPurpose = Field(sa_column=Column(StrEnumType(TokenPurpose, 24), nullable=False))
    token_hash: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))
    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    expira_en: datetime = Field(sa_column=Column(TZDateTime, nullable=False))
    usado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    user: "User" = Relationship(back_populates="one_time_tokens")

    def esta_activo(self, ahora: datetime | None = None) -> bool:
        ahora = ahora or utcnow()
        return self.usado_en is None and self.expira_en > ahora
