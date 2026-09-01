"""Clan: el grupo pequeño donde la evidencia deja de ser un asunto privado (Fase 3).

Es la generalización del compañero, no su sustituto. La pareja 1:1 sigue existiendo
porque resuelve un caso que el clan no —dos personas que se conocen y se rinden cuentas
mutuamente—, y quien quiera las dos cosas puede tener las dos.

**Tres decisiones que conviene entender antes de tocar esta tabla.**

*Se entra por enlace, nunca por búsqueda.* No hay directorio de clanes ni forma de
encontrar uno sin que alguien de dentro te pase el código. Aquí se comparten fotos
personales; un buscador convertiría eso en una superficie de acoso, y el enlace es la
misma frontera que ya protege al compañero.

*El código no caduca, se rota.* El del compañero muere a las 72 horas porque se genera
para una persona concreta y un momento concreto. Un clan se llena en semanas y por
goteo, y obligar al líder a regenerar el enlace para invitar al quinto miembro es
fricción sin ganancia de seguridad: quien tenga el código puede entrar mientras haya
hueco, y el líder lo rota si se filtra.

*La membresía se archiva, no se borra.* `salido_en` en vez de un `DELETE`: la evidencia
que alguien aplaudió mientras estaba dentro sigue existiendo, y una fila borrada dejaría
esas reacciones apuntando a una pertenencia que el sistema ya no puede explicar.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel

from app.core import game
from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import ClanRole


class Clan(SQLModel, table=True):
    __tablename__ = "clan"
    __table_args__ = (
        # El tamaño se guarda por clan y no como constante global por la misma razón que
        # `hp_max` vive en el usuario: habilita clanes más grandes como recompensa o como
        # ventaja premium (Fase 5) sin migrar nada.
        CheckConstraint("max_miembros >= 2", name="ck_clan_max_miembros"),
    )

    id: int | None = Field(default=None, primary_key=True)
    nombre: str = Field(sa_column=Column(String(40), nullable=False))
    descripcion: str | None = Field(default=None, max_length=280)

    # Quién lo fundó, para la ficha del clan. El liderazgo actual no se lee de aquí sino
    # del rol de la membresía: el fundador puede haberse ido y el clan seguir vivo.
    fundador_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("user_account.id", ondelete="SET NULL")),
    )

    # SHA-256 del código de invitación, nunca el código en claro: mismo criterio que los
    # refresh tokens y las invitaciones de compañero. Quien lea una copia de la base de
    # datos no puede colarse en ningún clan.
    codigo_hash: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))

    max_miembros: int = Field(default=game.CLAN_MAX_MIEMBROS)

    # Interruptor de la validación por pares (Fase 3). Apagado por defecto: la
    # autoaprobación es el camino que ya funciona, y el jurado cambia el estado que
    # alimenta XP, HP y racha. Un clan lo enciende cuando quiere jugar así, y apagarlo
    # vuelve al comportamiento anterior sin migrar nada ni tocar la evidencia ya juzgada.
    jurado_activo: bool = Field(default=False)

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    disuelto_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def activo(self) -> bool:
        return self.disuelto_en is None


class ClanMember(SQLModel, table=True):
    __tablename__ = "clan_member"
    __table_args__ = (
        # Un clan a la vez. El índice es parcial —solo cuenta la membresía viva— porque la
        # tabla guarda también las pasadas: sin el `WHERE`, quien saliera de un clan no
        # podría entrar en otro nunca más.
        Index(
            "uq_clan_member_activa",
            "user_id",
            unique=True,
            postgresql_where=Column("salido_en").is_(None),
            sqlite_where=Column("salido_en").is_(None),
        ),
        Index("ix_clan_member_clan_salido", "clan_id", "salido_en"),
    )

    id: int | None = Field(default=None, primary_key=True)
    clan_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("clan.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    rol: ClanRole = Field(
        default=ClanRole.MIEMBRO,
        sa_column=Column(StrEnumType(ClanRole, 16), nullable=False),
    )

    unido_en: datetime = Field(default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False))
    salido_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    @property
    def activa(self) -> bool:
        return self.salido_en is None

    @property
    def es_lider(self) -> bool:
        return self.rol is ClanRole.LIDER
