"""Entrar, registrarse y vincular con Google (Fase 7, ADR-035).

Lo que este módulo decide, y que no es del proveedor:

- **Una cuenta de Google sin correo confirmado no entra.** Google lo dice en el
  `id_token` y hay cuentas de Workspace donde es falso; darlas por buenas equivaldría a
  dejar que alguien reclame una dirección que no ha demostrado tener.
- **Si el correo ya tiene cuenta en Kaizu, se vincula en lugar de fallar.** No abre
  ninguna puerta nueva: quien controla ese buzón ya podía entrar pidiendo un
  restablecimiento de contraseña. Lo que evita es la pantalla sin salida de "ese correo ya
  existe" delante de alguien que acaba de demostrar que es suyo.
- **Google no da edad ni acepta los términos por nadie**, así que una cuenta nueva no se
  crea aquí: el vaivén termina en un token de registro de vida corta y la persona rellena
  lo que falta. Es lo que mantiene en pie la edad mínima y el consentimiento (DECISIONS.md
  §6.1).
- **Desvincular exige tener contraseña.** Sin ella, quitar Google es cerrarse la puerta
  desde dentro.
"""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlmodel import Session, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import security
from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError, UnauthorizedError
from app.identity import google
from app.identity.google import GoogleError, IdentidadGoogle
from app.models.user import User
from app.schemas.auth import GoogleSignupRequest, TokenPair
from app.services import auth as auth_service

logger = logging.getLogger(__name__)

Proposito = Literal["entrar", "vincular", "confirmar"]

# Dónde aterriza el navegador al volver de Google, por propósito. Son pantallas del
# frontend y no de la API, por lo mismo que en Strava: el navegador está en el frontend y
# la sesión vive en sus cookies (ADR-010). Cada una hay que declararla en la consola de
# Google, que solo acepta redirecciones exactas.
#
# `confirmar` reutiliza la pantalla de `vincular` a propósito, y no por ahorrar código:
# cada URI nueva hay que declararla a mano en la consola de Google, y una que se olvide es
# un flujo que falla en producción y en ningún otro sitio. Las dos salen del perfil y las
# dos vuelven a él; lo que las distingue —qué se hace con la identidad al volver— viaja
# firmado dentro del `state`, que es donde no lo puede tocar nadie.
_PANTALLAS: dict[str, str] = {
    "entrar": "/entrar/google",
    "vincular": "/perfil/google",
    "confirmar": "/perfil/google",
}


@dataclass(frozen=True, slots=True)
class Inicio:
    """La URL a la que mandar el navegador y el `state` que hay que guardar."""

    url: str
    state: str


@dataclass(frozen=True, slots=True)
class RegistroPendiente:
    """Lo que Google ya sabe de alguien que todavía no tiene cuenta."""

    token: str
    email: str
    nombre: str | None
    username_sugerido: str


@dataclass(frozen=True, slots=True)
class Resultado:
    """O hay sesión, o falta terminar de registrarse. Nunca las dos cosas."""

    tokens: TokenPair | None = None
    registro: RegistroPendiente | None = None


def disponible() -> bool:
    return google.activo()


def redirect_uri(proposito: Proposito) -> str:
    return f"{settings.FRONTEND_ORIGIN}{_PANTALLAS[proposito]}"


# --- Ida ---


def iniciar(proposito: Proposito, user: User | None = None) -> Inicio:
    """Prepara el vaivén: URL de Google y `state` firmado.

    El `state` es un JWT de vida corta con el propósito, el `nonce` y —al vincular— el id
    de quien lo pidió. Va firmado para que no se pueda inventar, pero eso solo no basta
    contra el CSRF: quien lo guarda es el frontend, en una cookie `httpOnly` que compara
    al volver. Un `state` que solo viaja por la URL lo puede colocar cualquiera.
    """
    _exigir_disponible()
    nonce = secrets.token_urlsafe(16)
    state = security.create_token(
        str(user.id) if user else "anonimo",
        "oauth_state",
        {"proposito": proposito, "nonce": nonce},
    )
    return Inicio(
        url=google.url_de_autorizacion(state, nonce, redirect_uri(proposito)),
        state=state,
    )


# --- Vuelta ---


def entrar(session: Session, code: str, state: str, state_esperado: str) -> Resultado:
    identidad = _identidad(code, state, state_esperado, "entrar")

    por_sub = _por_google_sub(session, identidad.sub)
    if por_sub is not None:
        logger.info("Entrada con Google", extra={"user_id": por_sub.id})
        return Resultado(tokens=auth_service.emitir_tokens(session, por_sub))

    existente = auth_service.get_by_email(session, identidad.email)
    if existente is not None:
        _vincular(session, existente, identidad)
        logger.info("Cuenta vinculada a Google al entrar", extra={"user_id": existente.id})
        return Resultado(tokens=auth_service.emitir_tokens(session, existente))

    return Resultado(registro=_registro_pendiente(session, identidad))


def completar_registro(session: Session, datos: GoogleSignupRequest) -> tuple[User, TokenPair]:
    """Crea la cuenta con lo que Google confirmó más lo que la persona ha rellenado.

    El correo y el `sub` salen del token de registro y no del cuerpo de la petición: si
    viajaran en el formulario, cualquiera podría darse de alta con el correo de otro.
    """
    _exigir_disponible()
    claims = security.decode_token(datos.registro_token, "registro")
    if claims is None:
        raise UnauthorizedError(
            "El registro ha caducado. Vuelve a entrar con Google.", code="registro_caducado"
        )
    sub = str(claims.get("sub") or "")
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email:
        raise UnauthorizedError("El registro no es válido", code="registro_invalido")

    # Entre que se emitió el token y se rellenó el formulario pudo crearse la cuenta en
    # otra pestaña. Se comprueban las dos formas de que ya exista.
    if _por_google_sub(session, sub) is not None or auth_service.get_by_email(session, email):
        raise ConflictError(
            "Esa cuenta ya existe. Vuelve a entrar con Google.", code="cuenta_ya_existe"
        )
    if auth_service.get_by_username(session, datos.username) is not None:
        raise ConflictError("Ese nombre de usuario ya está cogido", code="username_ocupado")

    ahora = datetime.now(UTC)
    user = User(
        email=email,
        username=datos.username,
        # Sin contraseña: la cuenta se abre con Google y se le puede poner una después
        # desde el perfil. `password_hash` es nullable justo para esto.
        password_hash=None,
        google_sub=sub,
        display_name=datos.display_name or datos.username,
        timezone=datos.timezone,
        fecha_nacimiento=datos.fecha_nacimiento,
        consent_terminos_en=ahora,
        consent_evidencia_en=ahora if datos.consiente_evidencia else None,
        # Verificado sin mandar ningún correo: Google ya lo confirmó, y eso es exactamente
        # lo que el enlace de verificación comprueba.
        email_verificado_en=ahora,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    capture(Event.SIGNUP, str(user.id), {"timezone": user.timezone, "metodo": "google"})
    logger.info("Usuario registrado con Google", extra={"user_id": user.id})
    return user, auth_service.emitir_tokens(session, user)


def vincular(session: Session, user: User, code: str, state: str, state_esperado: str) -> User:
    """Ata una cuenta de Google a la sesión abierta, desde el perfil."""
    claims = _claims_del_state(state, state_esperado, "vincular")
    if str(claims.get("sub")) != str(user.id):
        # El `state` lo emitió otra sesión: o alguien está pegando enlaces ajenos, o hay
        # dos cuentas abiertas en el mismo navegador. En los dos casos, no se vincula.
        raise BadRequestError("Esa autorización no es de esta cuenta", code="state_de_otra_cuenta")
    identidad = _canjear(code, str(claims.get("nonce") or ""), "vincular")

    otra = _por_google_sub(session, identidad.sub)
    if otra is not None and otra.id != user.id:
        raise ConflictError(
            "Esa cuenta de Google ya está en otra cuenta de Kaizu", code="google_en_otra_cuenta"
        )
    _vincular(session, user, identidad)
    return user


def desvincular(session: Session, user: User) -> User:
    if user.google_sub is None:
        return user
    if not user.tiene_password:
        raise ConflictError(
            "Ponte una contraseña antes de quitar Google: es tu única forma de entrar",
            code="sin_otra_forma_de_entrar",
        )
    user.google_sub = None
    session.add(user)
    session.commit()
    session.refresh(user)
    logger.info("Google desvinculado", extra={"user_id": user.id})
    return user


def confirmar_identidad(
    session: Session, user: User, code: str, state: str, state_esperado: str
) -> None:
    """Vuelve a demostrar, con Google, que quien pide algo grave es el dueño de la cuenta.

    Es el equivalente a volver a escribir la contraseña antes de una acción irreversible,
    para las cuentas que no tienen ninguna. Sin esto, el borrado de cuenta —que exige
    contraseña— era sencillamente imposible para quien abrió la suya con Google: quedaba
    obligado a inventarse una credencial para poder ejercer el derecho de supresión, que
    es justo al revés de como debería ser.

    Se compara el `sub` y no el correo. El correo de una cuenta de Google puede cambiar y
    el `sub` no (ADR-035); si alguien pasa por Google con **otra** cuenta, la confirmación
    no vale aunque el correo cuadre.
    """
    _ = session  # la firma la iguala con el resto del módulo; aquí no hace falta consultar
    claims = _claims_del_state(state, state_esperado, "confirmar")
    if str(claims.get("sub")) != str(user.id):
        raise BadRequestError("Esa autorización no es de esta cuenta", code="state_de_otra_cuenta")
    if user.google_sub is None:
        raise BadRequestError("Esta cuenta no tiene Google vinculado", code="sin_google_vinculado")

    identidad = _canjear(code, str(claims.get("nonce") or ""), "confirmar")
    if not secrets.compare_digest(identidad.sub, user.google_sub):
        # Ha entrado en Google con otra cuenta. Es el caso del ordenador compartido, y
        # dejarlo pasar convertiría la confirmación en un trámite que aprueba cualquiera.
        raise UnauthorizedError(
            "Esa no es la cuenta de Google de este perfil", code="google_de_otra_cuenta"
        )
    logger.info("Identidad confirmada con Google", extra={"user_id": user.id})


# --- Piezas ---


def _identidad(code: str, state: str, state_esperado: str, proposito: Proposito) -> IdentidadGoogle:
    claims = _claims_del_state(state, state_esperado, proposito)
    return _canjear(code, str(claims.get("nonce") or ""), proposito)


def _claims_del_state(state: str, state_esperado: str, proposito: Proposito) -> dict:
    _exigir_disponible()
    # `compare_digest` y no `==`: son cadenas secretas y la comparación no debe filtrar
    # cuántos caracteres iniciales coincidían.
    if not state or not secrets.compare_digest(state, state_esperado):
        raise BadRequestError(
            "La autorización no corresponde a este navegador. Inténtalo otra vez.",
            code="state_no_coincide",
        )
    claims = security.decode_token(state, "oauth_state")
    if claims is None:
        raise BadRequestError(
            "La autorización ha caducado. Vuelve a intentarlo.", code="state_invalido"
        )
    if claims.get("proposito") != proposito:
        # Un `state` emitido para vincular no puede usarse para entrar: son dos endpoints
        # con dos comprobaciones distintas detrás.
        raise BadRequestError("Esa autorización era para otra cosa", code="state_de_otro_uso")
    return claims


def _canjear(code: str, nonce: str, proposito: Proposito) -> IdentidadGoogle:
    if not code:
        raise BadRequestError("Falta el código de autorización", code="sin_codigo")
    try:
        identidad = google.canjear_codigo(code, redirect_uri(proposito), nonce)
    except GoogleError as exc:
        logger.warning("Fallo al canjear el código de Google: %s", exc)
        raise BadRequestError(
            "Google no ha confirmado la autorización. Vuelve a intentarlo.",
            code="google_rechazo",
        ) from exc
    if not identidad.email_verificado:
        raise BadRequestError(
            "Google no ha confirmado ese correo, así que no podemos usarlo para entrar",
            code="email_google_sin_verificar",
        )
    return identidad


def _por_google_sub(session: Session, sub: str) -> User | None:
    return session.exec(select(User).where(User.google_sub == sub)).first()


def _vincular(session: Session, user: User, identidad: IdentidadGoogle) -> None:
    if user.google_sub is not None and user.google_sub != identidad.sub:
        raise ConflictError(
            "Esta cuenta ya está vinculada a otra cuenta de Google", code="ya_vinculada"
        )
    user.google_sub = identidad.sub
    if not user.email_verificado:
        # Google ha confirmado la dirección: mandar un enlace para confirmar lo mismo otra
        # vez sería pedirle a la persona que demuestre algo que acaba de demostrar.
        user.email_verificado_en = datetime.now(UTC)
    session.add(user)
    session.commit()
    session.refresh(user)


def _registro_pendiente(session: Session, identidad: IdentidadGoogle) -> RegistroPendiente:
    return RegistroPendiente(
        token=security.create_token(identidad.sub, "registro", {"email": identidad.email}),
        email=identidad.email,
        nombre=identidad.nombre,
        username_sugerido=_username_libre(session, identidad.email),
    )


def _username_libre(session: Session, email: str) -> str:
    """Una sugerencia, no una asignación: el formulario la deja cambiar.

    Se parte de lo que hay antes de la arroba porque es lo que la persona reconoce como
    suyo. Si está cogido se prueban sufijos; si tampoco, se devuelve el candidato a secas
    y el formulario dirá que está ocupado, que es mejor que inventar `ana_84719`.
    """
    base = "".join(c for c in email.split("@")[0].lower() if c.isalnum() or c == "_")[:16]
    candidato = base if len(base) >= 3 else f"{base}_kaizu"[:20]
    if auth_service.get_by_username(session, candidato) is None:
        return candidato
    for sufijo in range(2, 10):
        alternativa = f"{candidato[:18]}{sufijo}"
        if auth_service.get_by_username(session, alternativa) is None:
            return alternativa
    return candidato


def _exigir_disponible() -> None:
    if not disponible():
        raise ConflictError(
            "Entrar con Google no está configurado en este servidor", code="google_inactivo"
        )
