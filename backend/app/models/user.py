"""Usuario: identidad, perfil y estado del juego.

El estado del juego (HP, XP, racha, coins) vive en la misma fila que la identidad y no en
una tabla aparte: se lee entero en cada request del HUD (Fase 2) y separarlo obligaría a
un JOIN en el camino más caliente de la app a cambio de nada.

Los campos de juego existen desde la Fase 1 aunque nadie los mueva todavía: el cierre de
día de Fase 2 necesita `timezone` y `fecha_ultimo_cierre` desde el primer usuario
registrado, y reconstruir el pasado de una racha a mano no es posible (DECISIONS.md §4.1).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Column, Date, Index, String
from sqlmodel import Field, Relationship, SQLModel

from app.core import game
from app.db.types import HPNumeric, StrEnumType, TZDateTime, utcnow
from app.models.enums import AccountStatus, TemaInterfaz

if TYPE_CHECKING:  # pragma: no cover
    from app.models.habit import Habit
    from app.models.token import OneTimeToken, RefreshToken


class User(SQLModel, table=True):
    __tablename__ = "user_account"  # "user" es palabra reservada en Postgres
    __table_args__ = (Index("ix_user_account_timezone", "timezone"),)

    id: int | None = Field(default=None, primary_key=True)

    # --- Identidad ---
    # Email y username se normalizan a minúsculas en el servicio: la unicidad en Postgres
    # distingue mayúsculas, así que sin normalizar `Ana@x.com` y `ana@x.com` serían dos
    # cuentas distintas para la base de datos y la misma para el proveedor de correo.
    email: str = Field(sa_column=Column(String(320), unique=True, index=True, nullable=False))
    username: str = Field(sa_column=Column(String(20), unique=True, index=True, nullable=False))
    # Nullable a propósito: entrar con Google (Fase 7) crea usuarios sin contraseña.
    password_hash: str | None = Field(default=None, max_length=128)
    # El identificador estable de la cuenta de Google (`sub` del `id_token`), no su
    # correo: el correo de una cuenta de Google puede cambiar y el `sub` no. Es una
    # columna y no una tabla de identidades federadas porque solo hay un proveedor, y una
    # tabla con una fila por usuario es un JOIN a cambio de nada (ADR-035, que también
    # dice cuándo dejaría de serlo).
    google_sub: str | None = Field(
        default=None, sa_column=Column(String(64), unique=True, index=True, nullable=True)
    )

    # --- Perfil ---
    display_name: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=280)
    # Clave del objeto en el bucket, nunca una URL: se firma en cada lectura (ADR-003).
    avatar_key: str | None = Field(default=None, max_length=255)

    # --- Contexto temporal (DECISIONS.md §4.1) ---
    timezone: str = Field(default="Europe/Madrid", max_length=64)
    fecha_nacimiento: date = Field(sa_column=Column(Date, nullable=False))

    # --- Estado del juego (se mueve en Fase 2) ---
    nivel: int = Field(default=1, ge=1, le=game.MAX_LEVEL)
    xp_total: int = Field(default=0, ge=0)
    hp_actual: Decimal = Field(
        default=Decimal(game.HP_MAX), sa_column=Column(HPNumeric, nullable=False)
    )
    # Por usuario y no como constante global: habilita subir el techo como recompensa.
    hp_max: int = Field(default=game.HP_MAX, ge=1)
    racha_actual: int = Field(default=0, ge=0)
    racha_maxima: int = Field(default=0, ge=0)
    coins: int = Field(default=0, ge=0)
    # Escudos de racha comprados en la tienda (DECISIONS.md §2.5). Cada uno absorbe un día
    # fallado sin romper la racha. Es un contador y no filas: no hay nada que distinga un
    # escudo de otro, y el histórico de compras no cambia ninguna decisión del juego.
    escudos_racha: int = Field(default=0, ge=0)

    # --- Interfaz (Fase 5) ---
    # El tema de color elegido. Vive en el usuario y no en la suscripción a propósito: se
    # conserva al darse de baja, de forma que volver a suscribirse devuelve la interfaz
    # como estaba en lugar de obligar a elegir otra vez. Mientras no haya premium se pinta
    # el tema libre, y eso lo decide `services/premium.tema_efectivo`, no esta columna.
    tema: TemaInterfaz = Field(
        default=TemaInterfaz.KAIZU,
        sa_column=Column(StrEnumType(TemaInterfaz, 16), nullable=False),
    )

    estado_cuenta: AccountStatus = Field(
        default=AccountStatus.ACTIVA,
        sa_column=Column(StrEnumType(AccountStatus, 16), nullable=False, index=True),
    )
    bloqueada_desde: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Qué día local cerró el worker por última vez para este usuario: es lo que le permite
    # saber qué días le faltan tras una caída, en vez de asumir que solo falta el de ayer.
    fecha_ultimo_cierre: date | None = Field(default=None, sa_column=Column(Date))

    # --- Moderación (DECISIONS.md §6.3) ---
    # Un booleano y no una tabla de roles: en el MVP solo hay una capacidad extra —entrar
    # en la cola de moderación— y un sistema de permisos con un solo permiso es andamiaje.
    # Se concede desde la base de datos (`python -m app.db.grant_admin <email>`), nunca
    # desde la API: un endpoint que otorga administradores es un endpoint que se puede
    # llamar por error.
    es_admin: bool = Field(default=False, index=True)
    # Suspensión por moderación, distinta del bloqueo por HP 0: aquella se resuelve
    # cumpliendo un día, esta no se resuelve sola.
    suspendido_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    motivo_suspension: str | None = Field(default=None, max_length=280)

    # --- Cumplimiento (DECISIONS.md §6.1) ---
    email_verificado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    consent_terminos_en: datetime = Field(sa_column=Column(TZDateTime, nullable=False))
    # Separado del anterior y revocable: la evidencia de ejercicio, sueño o alimentación
    # puede ser dato de salud (art. 9 RGPD) y no puede ampararse en la misma casilla que
    # los términos del servicio.
    consent_evidencia_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))
    # Tercer consentimiento, también aparte y también revocable (Fase 4, ADR-026): mandar
    # una foto personal a un tercero para que opine si es coherente no es lo mismo que
    # guardarla en un bucket propio, y no puede ampararse en la misma casilla. Apagado por
    # defecto: quien no diga nada, no manda nada.
    consent_ia_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    actualizado_en: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(TZDateTime, nullable=False, onupdate=utcnow),
    )

    habits: list["Habit"] = Relationship(
        back_populates="user",
        cascade_delete=True,
        sa_relationship_kwargs={"lazy": "selectin"},
    )
    refresh_tokens: list["RefreshToken"] = Relationship(back_populates="user", cascade_delete=True)
    one_time_tokens: list["OneTimeToken"] = Relationship(back_populates="user", cascade_delete=True)

    @property
    def email_verificado(self) -> bool:
        return self.email_verificado_en is not None

    @property
    def tiene_password(self) -> bool:
        """Falso en las cuentas creadas con Google que nunca se pusieron una.

        Lo consulta el perfil para no ofrecer desvincular Google a quien se quedaría sin
        ninguna forma de entrar.
        """
        return self.password_hash is not None

    @property
    def suspendido(self) -> bool:
        return self.suspendido_en is not None
