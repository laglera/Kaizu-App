"""Contratos del perfil de usuario."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.core.time import is_valid_timezone
from app.models.enums import AccountStatus, TemaInterfaz


class UserPublic(BaseModel):
    """Lo que se puede enseñar a otro usuario (el compañero de Fase 2).

    Deliberadamente sin email ni fecha de nacimiento: no son datos que la pantalla del
    compañero necesite, y un schema que los incluye acaba filtrándolos en cuanto alguien
    reutiliza el endpoint.
    """

    id: int
    username: str
    display_name: str | None
    avatar_url: str | None = None
    bio: str | None
    nivel: int
    racha_actual: int
    # Fase 5: el distintivo de quien paga la factura. Se enseña a los compañeros de clan y
    # no da nada —ni monedas, ni XP, ni voto extra— igual que una insignia (ADR-029).
    premium: bool = False


class UserMe(UserPublic):
    """El propio usuario: incluye lo que solo él debe ver."""

    email: str
    email_verificado: bool
    timezone: str
    fecha_nacimiento: date
    xp_total: int
    hp_actual: Decimal
    hp_max: int
    racha_maxima: int
    coins: int
    escudos_racha: int
    estado_cuenta: AccountStatus
    # La interfaz enseña el enlace al panel de moderación solo a quien lo tiene. La
    # autorización real la hace el backend en cada endpoint; esto solo evita un enlace
    # que lleva a un 403.
    es_admin: bool
    # Cómo puede entrar esta cuenta (Fase 7). El perfil los necesita los dos para no
    # ofrecer quitar Google a quien se quedaría fuera, ni pedir la contraseña actual a
    # quien nunca tuvo ninguna.
    tiene_password: bool
    google_vinculado: bool
    consent_evidencia: bool
    # Tercer consentimiento (Fase 4): mandar la foto a un modelo de visión para que
    # opine si es coherente con el hábito. Apagado por defecto.
    consent_ia: bool
    # El tema que hay que pintar, que no siempre es el guardado: quien deja de ser premium
    # conserva su elección y ve el tema libre (`services/premium.tema_efectivo`).
    tema: TemaInterfaz
    creado_en: datetime


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=280)
    timezone: str | None = None
    # Revocable: el usuario puede retirar el consentimiento de evidencia sin borrar la
    # cuenta. Retirarlo impide subir evidencia nueva (Fase 2), no borra la existente.
    consiente_evidencia: bool | None = None
    # Revocable igual que el anterior. Retirarlo no borra los dictámenes ya emitidos:
    # deja de mandarse nada nuevo, que es lo que el consentimiento gobierna.
    consiente_ia: bool | None = None

    @field_validator("timezone")
    @classmethod
    def timezone_valida(cls, valor: str | None) -> str | None:
        if valor is not None and not is_valid_timezone(valor):
            raise ValueError(f"Zona horaria desconocida: {valor}")
        return valor


class AvatarResponse(BaseModel):
    avatar_url: str


class AccountDeleteRequest(BaseModel):
    """Borrar la cuenta exige volver a demostrar quién eres: es irreversible y se lleva por
    delante los objetos del bucket.

    Dos formas de demostrarlo, porque hay dos formas de tener cuenta. La contraseña, si la
    hay. Y si no —quien abrió la suya con Google y nunca se puso una— otro vaivén con
    Google, que es exactamente la misma prueba: que quien está delante controla la
    credencial con la que se entra. Exigir contraseña sin excepción obligaba a inventarse
    una para poder borrarse, que es al revés de como debería funcionar un derecho.
    """

    password: str | None = None
    # El código y el `state` que vuelven de Google, más el `state` que el frontend tenía
    # guardado. Los mismos tres campos que `GoogleCallbackRequest`, y por el mismo motivo:
    # un `state` que solo viaja por la URL lo puede colocar cualquiera.
    google_code: str | None = None
    google_state: str | None = None
    google_state_esperado: str | None = None
