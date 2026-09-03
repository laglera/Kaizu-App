"""Endpoints de registro, sesión y credenciales.

El router no contiene reglas: valida el cuerpo, llama al servicio y traduce el resultado.
Todo lo que decide algo —qué revela un error, cuándo se revocan sesiones, qué caduca—
vive en `app.services.auth`, donde se puede probar sin HTTP.
"""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.schemas.auth import (
    EmailRequest,
    LoginRequest,
    MessageResponse,
    PasswordChangeRequest,
    PasswordResetRequest,
    RefreshRequest,
    SignupRequest,
    TokenPair,
    VerifyEmailRequest,
)
from app.schemas.user import UserMe
from app.services import auth as auth_service
from app.services import users as users_service

router = APIRouter(prefix="/auth", tags=["auth"])

# Respuesta idéntica exista o no la cuenta: la diferencia entre "te hemos enviado un
# correo" y "ese correo no está registrado" es un buscador de cuentas.
RESPUESTA_NEUTRA = "Si ese correo tiene una cuenta, recibirás un mensaje en unos minutos."


@router.post("/signup", response_model=UserMe, status_code=status.HTTP_201_CREATED)
def signup(datos: SignupRequest, session: SessionDep) -> UserMe:
    user = auth_service.signup(session, datos)
    return users_service.a_privado(session, user)


@router.post("/login", response_model=TokenPair)
def login(datos: LoginRequest, session: SessionDep) -> TokenPair:
    _, tokens = auth_service.login(session, datos)
    return tokens


@router.post("/refresh", response_model=TokenPair)
def refresh(datos: RefreshRequest, session: SessionDep) -> TokenPair:
    return auth_service.refrescar(session, datos.refresh_token)


@router.post("/logout", response_model=MessageResponse)
def logout(datos: RefreshRequest, session: SessionDep) -> MessageResponse:
    auth_service.logout(session, datos.refresh_token)
    return MessageResponse(detail="Sesión cerrada")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(user: CurrentUser, session: SessionDep) -> MessageResponse:
    revocadas = auth_service.revocar_todas_las_sesiones(session, user.id)
    return MessageResponse(detail=f"{revocadas} sesiones cerradas")


@router.post("/verify-email", response_model=UserMe)
def verify_email(datos: VerifyEmailRequest, session: SessionDep) -> UserMe:
    user = auth_service.verificar_email(session, datos.token)
    return users_service.a_privado(session, user)


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(user: CurrentUser, session: SessionDep) -> MessageResponse:
    auth_service.enviar_verificacion(session, user)
    return MessageResponse(detail="Si tu correo está sin confirmar, te hemos enviado el enlace.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(datos: EmailRequest, session: SessionDep) -> MessageResponse:
    auth_service.solicitar_reset_password(session, datos.email)
    return MessageResponse(detail=RESPUESTA_NEUTRA)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(datos: PasswordResetRequest, session: SessionDep) -> MessageResponse:
    auth_service.restablecer_password(session, datos.token, datos.password)
    return MessageResponse(detail="Contraseña actualizada. Vuelve a iniciar sesión.")


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    datos: PasswordChangeRequest, user: CurrentUser, session: SessionDep
) -> MessageResponse:
    auth_service.cambiar_password(session, user, datos.password_actual, datos.password)
    return MessageResponse(detail="Contraseña actualizada. Vuelve a iniciar sesión.")


@router.get("/password-policy", response_model=dict)
def password_policy() -> dict:
    """La política vive en el backend: el formulario la lee en vez de duplicarla."""
    return {
        "min_length": settings.PASSWORD_MIN_LENGTH,
        "max_bytes": 72,
        "min_signup_age": settings.MIN_SIGNUP_AGE,
    }
