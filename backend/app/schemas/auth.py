"""Contratos de registro, login y gestión de credenciales."""

import re
from datetime import date
from typing import Annotated, Self

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.config import settings
from app.core.security import MAX_PASSWORD_BYTES
from app.core.time import is_valid_timezone

USERNAME_PATTERN = r"^[a-z0-9_]{3,20}$"

Username = Annotated[str, Field(min_length=3, max_length=20)]


def _validar_password(valor: str) -> str:
    if len(valor) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"La contraseña debe tener al menos {settings.PASSWORD_MIN_LENGTH} caracteres"
        )
    # bcrypt ignora en silencio lo que pase de 72 bytes (ADR-002): se rechaza aquí para
    # que el usuario vea un error en el formulario y no una contraseña truncada sin avisar.
    if len(valor.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"La contraseña no puede superar {MAX_PASSWORD_BYTES} bytes")
    return valor


class PasswordMixin(BaseModel):
    password: str

    @field_validator("password")
    @classmethod
    def password_valida(cls, valor: str) -> str:
        return _validar_password(valor)


class AltaBase(BaseModel):
    """Lo que hace falta para abrir una cuenta, venga de donde venga.

    Está separado de `SignupRequest` porque el alta con Google (Fase 7) pide exactamente
    esto y nada de contraseña ni de correo: el correo lo pone el token de registro que
    Google respalda. Duplicar la edad mínima y los términos en un segundo schema sería
    duplicar el cumplimiento, que es justo lo que no puede divergir.
    """

    username: Username
    fecha_nacimiento: date
    # El navegador la detecta con `Intl.DateTimeFormat().resolvedOptions().timeZone` y el
    # formulario la deja editar. Sin ella el juego no tiene concepto de "día"
    # (DECISIONS.md §4.1) y no es un dato que se pueda reconstruir después.
    timezone: str = "Europe/Madrid"
    display_name: str | None = Field(default=None, max_length=40)
    acepta_terminos: bool
    # Separado de los términos y opcional: la evidencia puede ser dato de salud (art. 9
    # RGPD) y su base legal es el consentimiento explícito, que no puede ir empaquetado
    # con la aceptación del servicio. Se puede dar más tarde desde el perfil.
    consiente_evidencia: bool = False

    @field_validator("username")
    @classmethod
    def username_valido(cls, valor: str) -> str:
        normalizado = valor.strip().lower()
        if not re.match(USERNAME_PATTERN, normalizado):
            raise ValueError("El usuario solo admite minúsculas, números y guion bajo (3-20)")
        return normalizado

    @field_validator("timezone")
    @classmethod
    def timezone_valida(cls, valor: str) -> str:
        if not is_valid_timezone(valor):
            raise ValueError(f"Zona horaria desconocida: {valor}")
        return valor

    @model_validator(mode="after")
    def requisitos_legales(self) -> Self:
        if not self.acepta_terminos:
            raise ValueError("Hay que aceptar los términos para crear la cuenta")
        edad = _edad_en_anios(self.fecha_nacimiento)
        if edad < settings.MIN_SIGNUP_AGE:
            raise ValueError(f"Hay que tener al menos {settings.MIN_SIGNUP_AGE} años")
        if edad > 120:
            raise ValueError("Fecha de nacimiento no válida")
        return self


class SignupRequest(AltaBase, PasswordMixin):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def email_normalizado(cls, valor: str) -> str:
        return valor.strip().lower()


class GoogleSignupRequest(AltaBase):
    """Segundo paso del alta con Google: lo que Google no puede decir por nadie.

    Sin `email` ni `password`. El correo va dentro de `registro_token`, firmado por el
    servidor tras verificar el `id_token`; aceptarlo en el cuerpo permitiría darse de alta
    con la dirección de otro.
    """

    registro_token: str


def _edad_en_anios(nacimiento: date, hoy: date | None = None) -> int:
    hoy = hoy or date.today()
    # El `<` compara la tupla (mes, día): resta un año si aún no ha llegado el cumpleaños.
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))


class LoginRequest(BaseModel):
    # Se admite email o username en el mismo campo: obligar a recordar cuál de los dos se
    # usó al registrarse es fricción sin ninguna contrapartida.
    identificador: str = Field(max_length=320)
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Segundos de vida del access token")


class EmailRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalizado(cls, valor: str) -> str:
        return valor.strip().lower()


class VerifyEmailRequest(BaseModel):
    token: str


class PasswordResetRequest(PasswordMixin):
    token: str


class PasswordChangeRequest(PasswordMixin):
    password_actual: str


class GoogleInicioResponse(BaseModel):
    """A dónde mandar el navegador y qué guardar mientras tanto."""

    url: str
    # El frontend lo guarda en una cookie `httpOnly` y lo devuelve al volver. Es lo que
    # ata la vuelta al mismo navegador que empezó (ADR-035).
    state: str


class GoogleCallbackRequest(BaseModel):
    code: str
    # El que trae la URL de vuelta y el que estaba guardado. Tienen que ser el mismo.
    state: str
    state_esperado: str


class GoogleRegistroOut(BaseModel):
    """Quien todavía no tiene cuenta: lo que Google ya sabe, para rellenar el resto."""

    registro_token: str
    email: str
    nombre: str | None = None
    username_sugerido: str


class GoogleCallbackResponse(BaseModel):
    """O sesión, o registro pendiente. Nunca las dos cosas a la vez."""

    tokens: TokenPair | None = None
    registro: GoogleRegistroOut | None = None


class MetodosResponse(BaseModel):
    """Con qué se puede entrar en este servidor. `google` es falso sin credenciales."""

    password: bool = True
    google: bool


class SetPasswordRequest(PasswordMixin):
    """Ponerse la primera contraseña, sin saber ninguna anterior porque no la hay."""


class MessageResponse(BaseModel):
    detail: str
