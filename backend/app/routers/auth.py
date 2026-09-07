"""Endpoints de registro, sesión y credenciales.

El router no contiene reglas: valida el cuerpo, llama al servicio y traduce el resultado.
Todo lo que decide algo —qué revela un error, cuándo se revocan sesiones, qué caduca—
vive en `app.services.auth`, donde se puede probar sin HTTP.
"""

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.core.ratelimit import consumir, limite
from app.schemas.auth import (
    EmailRequest,
    GoogleCallbackRequest,
    GoogleCallbackResponse,
    GoogleInicioResponse,
    GoogleRegistroOut,
    GoogleSignupRequest,
    LoginRequest,
    MessageResponse,
    MetodosResponse,
    PasswordChangeRequest,
    PasswordResetRequest,
    RefreshRequest,
    SetPasswordRequest,
    SignupRequest,
    TokenPair,
    VerifyEmailRequest,
)
from app.schemas.user import UserMe
from app.services import auth as auth_service
from app.services import google as google_service
from app.services import users as users_service

router = APIRouter(prefix="/auth", tags=["auth"])

# Respuesta idéntica exista o no la cuenta: la diferencia entre "te hemos enviado un
# correo" y "ese correo no está registrado" es un buscador de cuentas.
RESPUESTA_NEUTRA = "Si ese correo tiene una cuenta, recibirás un mensaje en unos minutos."


@router.post(
    "/signup",
    response_model=UserMe,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limite("signup"))],
)
def signup(datos: SignupRequest, session: SessionDep) -> UserMe:
    user = auth_service.signup(session, datos)
    return users_service.a_privado(session, user)


@router.post("/login", response_model=TokenPair, dependencies=[Depends(limite("login"))])
def login(datos: LoginRequest, session: SessionDep) -> TokenPair:
    _, tokens = auth_service.login(session, datos)
    return tokens


@router.post("/refresh", response_model=TokenPair, dependencies=[Depends(limite("refresh"))])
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


@router.post("/verify-email", response_model=UserMe, dependencies=[Depends(limite("verify_email"))])
def verify_email(datos: VerifyEmailRequest, session: SessionDep) -> UserMe:
    user = auth_service.verificar_email(session, datos.token)
    return users_service.a_privado(session, user)


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    dependencies=[Depends(limite("forgot_password"))],
)
def resend_verification(user: CurrentUser, session: SessionDep) -> MessageResponse:
    # Comparte regla con `forgot-password` porque comparte el recurso que agota: son los
    # dos endpoints que hacen salir un correo, y lo que se protege es el remitente.
    auth_service.enviar_verificacion(session, user)
    return MessageResponse(detail="Si tu correo está sin confirmar, te hemos enviado el enlace.")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(limite("forgot_password"))],
)
def forgot_password(datos: EmailRequest, session: SessionDep) -> MessageResponse:
    # Doble cuenta: por IP arriba y por dirección aquí. La de arriba frena a quien manda
    # mil correos a mil buzones; esta frena a quien manda mil al mismo. Contar por
    # dirección es seguro justo en este endpoint porque agotarla no le quita el acceso a
    # nadie —quien tiene contraseña sigue entrando— y lo que se raciona es cuántos
    # mensajes puede provocar un extraño hacia un buzón que no es suyo.
    #
    # No revela nada: la respuesta y el límite son los mismos exista o no la cuenta.
    consumir("forgot_password", f"email:{datos.email.strip().lower()}")
    auth_service.solicitar_reset_password(session, datos.email)
    return MessageResponse(detail=RESPUESTA_NEUTRA)


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(limite("reset_password"))],
)
def reset_password(datos: PasswordResetRequest, session: SessionDep) -> MessageResponse:
    auth_service.restablecer_password(session, datos.token, datos.password)
    return MessageResponse(detail="Contraseña actualizada. Vuelve a iniciar sesión.")


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    datos: PasswordChangeRequest, user: CurrentUser, session: SessionDep
) -> MessageResponse:
    auth_service.cambiar_password(session, user, datos.password_actual, datos.password)
    return MessageResponse(detail="Contraseña actualizada. Vuelve a iniciar sesión.")


@router.post("/set-password", response_model=MessageResponse)
def set_password(
    datos: SetPasswordRequest, user: CurrentUser, session: SessionDep
) -> MessageResponse:
    """Primera contraseña de una cuenta abierta con Google.

    Endpoint aparte de `change-password` y no un caso suyo: aquel exige la contraseña
    actual, y aquí la gracia es que no hay ninguna. Se niega si ya la hay, para que no sea
    un camino que salte la comprobación del anterior.
    """
    auth_service.poner_password(session, user, datos.password)
    return MessageResponse(detail="Contraseña guardada. Ya puedes entrar también sin Google.")


@router.get("/metodos", response_model=MetodosResponse)
def metodos() -> MetodosResponse:
    """Con qué se puede entrar aquí. Lo pregunta la pantalla de acceso para no pintar un
    botón de Google que este servidor no tiene configurado."""
    return MetodosResponse(google=google_service.disponible())


# --- Entrar con Google (Fase 7, ADR-035) ---


@router.get("/google/inicio", response_model=GoogleInicioResponse)
def google_inicio() -> GoogleInicioResponse:
    inicio = google_service.iniciar("entrar")
    return GoogleInicioResponse(url=inicio.url, state=inicio.state)


@router.post(
    "/google/callback",
    response_model=GoogleCallbackResponse,
    dependencies=[Depends(limite("google"))],
)
def google_callback(datos: GoogleCallbackRequest, session: SessionDep) -> GoogleCallbackResponse:
    """La vuelta de Google: o hay sesión, o falta terminar de registrarse.

    No devuelve 404 cuando la cuenta no existe: el correo que Google acaba de confirmar es
    suficiente para abrir una, y solo falta lo que Google no puede decir por nadie —la
    edad y los términos—.
    """
    resultado = google_service.entrar(session, datos.code, datos.state, datos.state_esperado)
    return GoogleCallbackResponse(
        tokens=resultado.tokens,
        registro=(
            GoogleRegistroOut(
                registro_token=resultado.registro.token,
                email=resultado.registro.email,
                nombre=resultado.registro.nombre,
                username_sugerido=resultado.registro.username_sugerido,
            )
            if resultado.registro
            else None
        ),
    )


@router.post(
    "/google/completar",
    response_model=TokenPair,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limite("google"))],
)
def google_completar(datos: GoogleSignupRequest, session: SessionDep) -> TokenPair:
    _, tokens = google_service.completar_registro(session, datos)
    return tokens


@router.get("/google/vincular", response_model=GoogleInicioResponse)
def google_inicio_vincular(user: CurrentUser) -> GoogleInicioResponse:
    """El mismo vaivén, pero con sesión abierta: el `state` lleva dentro de quién es."""
    inicio = google_service.iniciar("vincular", user)
    return GoogleInicioResponse(url=inicio.url, state=inicio.state)


@router.post("/google/vincular", response_model=UserMe, dependencies=[Depends(limite("google"))])
def google_vincular(datos: GoogleCallbackRequest, user: CurrentUser, session: SessionDep) -> UserMe:
    vinculado = google_service.vincular(
        session, user, datos.code, datos.state, datos.state_esperado
    )
    return users_service.a_privado(session, vinculado)


@router.get("/google/confirmar", response_model=GoogleInicioResponse)
def google_inicio_confirmar(user: CurrentUser) -> GoogleInicioResponse:
    """El vaivén que sustituye a "escribe tu contraseña" en las cuentas que no tienen.

    Vuelve por la misma pantalla que vincular —`/perfil/google`, ya declarada en la
    consola de Google— porque cada URI de redirección nueva hay que darla de alta a mano y
    una que se olvide falla solo en producción. Lo que las distingue va firmado dentro del
    `state`.
    """
    inicio = google_service.iniciar("confirmar", user)
    return GoogleInicioResponse(url=inicio.url, state=inicio.state)


@router.delete("/google", response_model=UserMe)
def google_desvincular(user: CurrentUser, session: SessionDep) -> UserMe:
    return users_service.a_privado(session, google_service.desvincular(session, user))


@router.get("/password-policy", response_model=dict)
def password_policy() -> dict:
    """La política vive en el backend: el formulario la lee en vez de duplicarla."""
    return {
        "min_length": settings.PASSWORD_MIN_LENGTH,
        "max_bytes": 72,
        "min_signup_age": settings.MIN_SIGNUP_AGE,
    }
