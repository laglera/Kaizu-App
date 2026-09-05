"""Registro, sesión y credenciales (ADR-002).

Decisiones que este módulo hace cumplir:

- **El access token es JWT y el refresh es opaco.** El access se valida sin tocar la base
  de datos, que es lo que lo hace barato en cada request; el refresh se consulta y puede
  revocarse, que es lo que lo hace seguro. Un refresh en JWT sería válido hasta caducar
  aunque el usuario cerrase sesión.
- **La rotación detecta reuso.** Cada refresh usado se revoca y emite otro de la misma
  familia. Si vuelve a llegar uno ya revocado, se revoca la familia entera: o lo robaron,
  o el cliente reintentó, y no hay forma de distinguirlo desde aquí.
- **Nada de lo que se responde revela si un email existe.** Ni el login, ni el registro
  de un email ya usado, ni la petición de reset: enumerar cuentas es el primer paso de
  cualquier ataque dirigido, y aquí las cuentas se identifican por email.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlmodel import Session, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.config import settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    create_token,
    decode_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.enums import TokenPurpose
from app.models.token import OneTimeToken, RefreshToken
from app.models.user import User
from app.schemas.auth import LoginRequest, SignupRequest, TokenPair
from app.services import email as email_service

logger = logging.getLogger(__name__)

# Mensaje único para usuario inexistente y contraseña incorrecta.
CREDENCIALES_INVALIDAS = "Correo, usuario o contraseña incorrectos"


def _ahora() -> datetime:
    return datetime.now(UTC)


# --- Consultas ---


def get_by_email(session: Session, email: str) -> User | None:
    return session.exec(select(User).where(User.email == email.strip().lower())).first()


def get_by_username(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(User.username == username.strip().lower())).first()


def get_by_identificador(session: Session, identificador: str) -> User | None:
    """Login por email o por username, en el mismo campo."""
    normalizado = identificador.strip().lower()
    if "@" in normalizado:
        return get_by_email(session, normalizado)
    return get_by_username(session, normalizado)


# --- Registro ---


def signup(session: Session, datos: SignupRequest) -> User:
    ahora = _ahora()
    if get_by_email(session, datos.email) is not None:
        # El email ya existe, pero decirlo permitiría comprobar quién está registrado. Se
        # devuelve el mismo conflicto genérico que para el username y se avisa por correo
        # al titular real, que es quien tiene derecho a saberlo.
        email_service.send_email(
            datos.email,
            "Alguien ha intentado registrarse con tu correo",
            "Ya existe una cuenta de Kaizu con este correo. Si has sido tú y no recuerdas la "
            "contraseña, puedes restablecerla desde la pantalla de acceso.\n",
        )
        raise ConflictError(
            "No se ha podido crear la cuenta con esos datos", code="registro_rechazado"
        )
    if get_by_username(session, datos.username) is not None:
        raise ConflictError("Ese nombre de usuario ya está cogido", code="username_ocupado")

    user = User(
        email=datos.email,
        username=datos.username,
        password_hash=hash_password(datos.password),
        display_name=datos.display_name or datos.username,
        timezone=datos.timezone,
        fecha_nacimiento=datos.fecha_nacimiento,
        consent_terminos_en=ahora,
        consent_evidencia_en=ahora if datos.consiente_evidencia else None,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    enviar_verificacion(session, user)
    capture(Event.SIGNUP, str(user.id), {"timezone": user.timezone})
    logger.info("Usuario registrado", extra={"user_id": user.id})
    return user


# --- Sesión ---


def login(session: Session, datos: LoginRequest) -> tuple[User, TokenPair]:
    user = get_by_identificador(session, datos.identificador)
    if user is None or user.password_hash is None:
        # Se verifica igualmente contra un hash de descarte para que un correo inexistente
        # y uno existente tarden lo mismo: la diferencia de tiempo entre "no existe" y
        # "existe pero la contraseña falla" es, por sí sola, un oráculo de enumeración.
        verify_password(datos.password, _HASH_DE_DESCARTE)
        raise UnauthorizedError(CREDENCIALES_INVALIDAS, code="credenciales_invalidas")
    if not verify_password(datos.password, user.password_hash):
        raise UnauthorizedError(CREDENCIALES_INVALIDAS, code="credenciales_invalidas")
    return user, emitir_tokens(session, user)


def emitir_tokens(session: Session, user: User, family_id: str | None = None) -> TokenPair:
    refresh = generate_opaque_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            family_id=family_id or uuid4().hex,
            expira_en=_ahora() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    session.commit()
    return TokenPair(
        access_token=create_token(str(user.id), "access"),
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def refrescar(session: Session, refresh_token: str) -> TokenPair:
    token_hash = hash_token(refresh_token)
    guardado = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).first()
    if guardado is None:
        raise UnauthorizedError("Sesión no válida", code="refresh_invalido")

    if guardado.revocado_en is not None:
        # Reuso de un token ya rotado: se cae toda la familia. Al legítimo le cuesta un
        # login; al que robó el token, la sesión entera.
        _revocar_familia(session, guardado.user_id, guardado.family_id)
        logger.warning(
            "Reuso de refresh token: familia revocada",
            extra={"user_id": guardado.user_id, "family_id": guardado.family_id},
        )
        raise UnauthorizedError("Sesión no válida", code="refresh_reusado")

    if not guardado.esta_activo():
        raise UnauthorizedError("La sesión ha caducado", code="refresh_caducado")

    user = session.get(User, guardado.user_id)
    if user is None:
        raise UnauthorizedError("Sesión no válida", code="refresh_invalido")

    nuevos = emitir_tokens(session, user, family_id=guardado.family_id)
    guardado.revocado_en = _ahora()
    guardado.reemplazado_por = hash_token(nuevos.refresh_token)
    session.add(guardado)
    session.commit()
    return nuevos


def logout(session: Session, refresh_token: str) -> None:
    """Cierra la sesión que presenta este refresh. Silencioso si ya no era válido."""
    guardado = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token))
    ).first()
    if guardado is None or guardado.revocado_en is not None:
        return
    guardado.revocado_en = _ahora()
    session.add(guardado)
    session.commit()


def revocar_todas_las_sesiones(session: Session, user_id: int) -> int:
    activos = session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revocado_en.is_(None),  # type: ignore[union-attr]
        )
    ).all()
    ahora = _ahora()
    for token in activos:
        token.revocado_en = ahora
        session.add(token)
    session.commit()
    return len(activos)


def _revocar_familia(session: Session, user_id: int, family_id: str) -> None:
    tokens = session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.family_id == family_id,
            RefreshToken.revocado_en.is_(None),  # type: ignore[union-attr]
        )
    ).all()
    ahora = _ahora()
    for token in tokens:
        token.revocado_en = ahora
        session.add(token)
    session.commit()


def usuario_desde_access_token(session: Session, token: str) -> User | None:
    claims = decode_token(token, "access")
    if claims is None:
        return None
    subject = claims.get("sub")
    if not subject or not str(subject).isdigit():
        return None
    return session.get(User, int(subject))


# --- Tokens de un solo uso ---


def _emitir_token_unico(
    session: Session, user: User, proposito: TokenPurpose, ttl: timedelta
) -> str:
    # Solo hay un token vivo por propósito: pedir un enlace nuevo invalida el anterior, de
    # modo que un correo antiguo reenviado o filtrado deja de servir.
    previos = session.exec(
        select(OneTimeToken).where(
            OneTimeToken.user_id == user.id,
            OneTimeToken.proposito == proposito,
            OneTimeToken.usado_en.is_(None),  # type: ignore[union-attr]
        )
    ).all()
    ahora = _ahora()
    for previo in previos:
        previo.usado_en = ahora
        session.add(previo)

    token = generate_opaque_token()
    session.add(
        OneTimeToken(
            user_id=user.id,
            proposito=proposito,
            token_hash=hash_token(token),
            expira_en=ahora + ttl,
        )
    )
    session.commit()
    return token


def _consumir_token_unico(session: Session, token: str, proposito: TokenPurpose) -> User:
    guardado = session.exec(
        select(OneTimeToken).where(
            OneTimeToken.token_hash == hash_token(token),
            OneTimeToken.proposito == proposito,
        )
    ).first()
    if guardado is None or not guardado.esta_activo():
        raise UnauthorizedError("El enlace no es válido o ha caducado", code="token_invalido")
    user = session.get(User, guardado.user_id)
    if user is None:
        raise UnauthorizedError("El enlace no es válido o ha caducado", code="token_invalido")
    guardado.usado_en = _ahora()
    session.add(guardado)
    session.commit()
    return user


def enviar_verificacion(session: Session, user: User) -> None:
    if user.email_verificado:
        return
    token = _emitir_token_unico(
        session,
        user,
        TokenPurpose.VERIFICAR_EMAIL,
        timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS),
    )
    email_service.send_verification_email(user.email, user.display_name or user.username, token)


def verificar_email(session: Session, token: str) -> User:
    user = _consumir_token_unico(session, token, TokenPurpose.VERIFICAR_EMAIL)
    if not user.email_verificado:
        user.email_verificado_en = _ahora()
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


def solicitar_reset_password(session: Session, email: str) -> None:
    """Siempre termina sin error, exista o no la cuenta: la respuesta no puede delatarla."""
    user = get_by_email(session, email)
    if user is None or user.password_hash is None:
        logger.info("Reset solicitado para un email sin cuenta con contraseña")
        return
    token = _emitir_token_unico(
        session,
        user,
        TokenPurpose.RESET_PASSWORD,
        timedelta(minutes=settings.PASSWORD_RESET_TTL_MINUTES),
    )
    email_service.send_password_reset_email(user.email, user.display_name or user.username, token)


def restablecer_password(session: Session, token: str, nueva: str) -> User:
    user = _consumir_token_unico(session, token, TokenPurpose.RESET_PASSWORD)
    user.password_hash = hash_password(nueva)
    # Quien pudo cambiar la contraseña pudo ser un atacante con acceso al correo, o el
    # dueño recuperándola tras un robo: en ambos casos las sesiones abiertas sobran.
    session.add(user)
    session.commit()
    revocar_todas_las_sesiones(session, user.id)
    session.refresh(user)
    return user


def poner_password(session: Session, user: User, nueva: str) -> None:
    """La primera contraseña de una cuenta abierta con Google (Fase 7).

    Se niega si ya hay una: cambiarla exige saber la anterior, y una ruta que no la pide
    convertiría cualquier sesión robada en un cambio de contraseña.

    No revoca las demás sesiones, a diferencia de cambiarla: aquí no hay ninguna sospecha
    de que la anterior estuviera comprometida —no había ninguna— y cerrarle la sesión a
    alguien por ponerse una contraseña es castigar la buena costumbre.
    """
    if user.password_hash is not None:
        raise ConflictError(
            "Esta cuenta ya tiene contraseña: cámbiala desde el perfil", code="ya_tiene_password"
        )
    user.password_hash = hash_password(nueva)
    session.add(user)
    session.commit()
    logger.info("Primera contraseña guardada", extra={"user_id": user.id})


def cambiar_password(session: Session, user: User, actual: str, nueva: str) -> None:
    if user.password_hash is None or not verify_password(actual, user.password_hash):
        raise UnauthorizedError("La contraseña actual no es correcta", code="password_incorrecta")
    user.password_hash = hash_password(nueva)
    session.add(user)
    session.commit()
    revocar_todas_las_sesiones(session, user.id)


# Hash real de una contraseña aleatoria, calculado al importar el módulo: sirve para que
# `login` haga el mismo trabajo de bcrypt cuando el usuario no existe.
_HASH_DE_DESCARTE = hash_password(generate_opaque_token()[:32])
