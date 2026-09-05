"""Hashing de contraseñas y emisión/verificación de JWT (ADR-002).

La Fase 0 deja la primitiva lista; los endpoints de registro/login son Fase 1.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

# Los cuatro tipos no son decoración: `decode_token` exige que el tipo coincida, y eso
# es lo que impide que un token emitido para una cosa valga para otra. Sin ellos, el
# `state` de un vaivén de OAuth sería un JWT indistinguible de un access token, y el
# `sub` numérico de Google se parecería demasiado a un id de usuario (Fase 7, ADR-035).
TokenType = Literal["access", "refresh", "oauth_state", "registro"]

# Cuánto vive cada tipo. Los dos de OAuth son cortos a propósito: el `state` solo tiene
# que sobrevivir a la pantalla de consentimiento de Google, y el de registro, al
# formulario que pide lo que Google no da (edad y términos).
OAUTH_STATE_TTL = timedelta(minutes=15)
REGISTRO_TTL = timedelta(minutes=30)

# bcrypt ignora silenciosamente todo lo que pase de 72 bytes: una contraseña más larga
# haría que dos secretos distintos con el mismo prefijo validaran igual. Se rechaza
# explícitamente en vez de truncar (la validación de entrada la hace el schema de Fase 1).
MAX_PASSWORD_BYTES = 72


def hash_password(plain: str) -> str:
    encoded = plain.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError(f"La contraseña no puede superar {MAX_PASSWORD_BYTES} bytes")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    encoded = plain.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, hashed.encode("utf-8"))
    except ValueError:
        return False  # hash con formato inválido


def _duracion(token_type: TokenType) -> timedelta:
    if token_type == "access":
        return timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    if token_type == "refresh":
        return timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    if token_type == "oauth_state":
        return OAUTH_STATE_TTL
    return REGISTRO_TTL


def create_token(
    subject: str, token_type: TokenType = "access", extra: dict[str, Any] | None = None
) -> str:
    """`extra` añade claims propios del tipo (el `nonce` de OAuth, el correo que Google ya
    ha confirmado). No puede pisar los reservados: un `extra` con `sub` dentro sería la
    forma de que un token de registro se convirtiera en uno de sesión ajena."""
    now = datetime.now(UTC)
    claims: dict[str, Any] = dict(extra or {})
    for reservado in ("sub", "type", "iat", "exp"):
        claims.pop(reservado, None)
    claims |= {"sub": subject, "type": token_type, "iat": now, "exp": now + _duracion(token_type)}
    return jwt.encode(claims, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: TokenType = "access") -> dict[str, Any] | None:
    """Devuelve los claims, o None si el token es inválido, ha expirado o no es del tipo pedido."""
    try:
        claims = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None
    if claims.get("type") != expected_type:
        return None
    return claims


# --- Tokens opacos (refresh, verificación de email, reset de contraseña) ---
#
# No son JWT a propósito: un refresh debe poder revocarse antes de expirar, y un JWT es
# válido mientras no caduque haga lo que haga el servidor. Estos son cadenas aleatorias
# cuyo hash se guarda en base de datos, así que revocar es escribir una fila.

TOKEN_BYTES = 32


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    """SHA-256 en hexadecimal.

    Sin bcrypt aquí, a diferencia de las contraseñas: estos tokens son 256 bits de
    aleatoriedad, no un secreto elegido por una persona, así que no hay diccionario que
    los ataque y sí hay una búsqueda por igualdad que debe usar el índice.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
