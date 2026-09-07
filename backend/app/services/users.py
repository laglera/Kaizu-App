"""Perfil de usuario: lectura, edición, avatar y borrado de cuenta."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlmodel import Session

from app.core.errors import BadRequestError, UnauthorizedError
from app.core.security import verify_password
from app.models.user import User
from app.schemas.user import AccountDeleteRequest, UserMe, UserPublic, UserUpdate
from app.services import auth as auth_service
from app.services import google as google_service
from app.services import premium as premium_service
from app.storage import client as storage

logger = logging.getLogger(__name__)


def avatar_url(user: User) -> str | None:
    """URL firmada de vida corta, nunca la clave ni una URL pública (ADR-003).

    Si el bucket no responde se devuelve `None` en lugar de propagar: un fallo del
    almacenamiento debe costar la foto de perfil, no la pantalla entera.
    """
    if not user.avatar_key:
        return None
    try:
        return storage.signed_url(user.avatar_key)
    except Exception:  # noqa: BLE001
        logger.warning("No se pudo firmar la URL del avatar", extra={"user_id": user.id})
        return None


def a_publico(user: User, premium: bool = False) -> UserPublic:
    """`premium` llega de fuera y no se consulta aquí: esta función se llama en bucle para
    los miembros de un clan, y una consulta escondida dentro sería una por fila. Quien
    necesita el distintivo pide el conjunto de una vez (`premium_service.premium_ids`)."""
    return UserPublic(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        avatar_url=avatar_url(user),
        bio=user.bio,
        nivel=user.nivel,
        racha_actual=user.racha_actual,
        premium=premium,
    )


def a_privado(session: Session, user: User) -> UserMe:
    premium = premium_service.es_premium(session, user)
    return UserMe(
        **a_publico(user, premium).model_dump(),
        email=user.email,
        email_verificado=user.email_verificado,
        tiene_password=user.tiene_password,
        google_vinculado=user.google_sub is not None,
        timezone=user.timezone,
        fecha_nacimiento=user.fecha_nacimiento,
        xp_total=user.xp_total,
        hp_actual=user.hp_actual,
        hp_max=user.hp_max,
        racha_maxima=user.racha_maxima,
        coins=user.coins,
        escudos_racha=user.escudos_racha,
        estado_cuenta=user.estado_cuenta,
        es_admin=user.es_admin,
        consent_evidencia=user.consent_evidencia_en is not None,
        consent_ia=user.consent_ia_en is not None,
        tema=premium_service.tema_efectivo(user, premium),
        creado_en=user.creado_en,
    )


def actualizar(session: Session, user: User, datos: UserUpdate) -> User:
    campos = datos.model_dump(exclude_unset=True)

    if "consiente_evidencia" in campos:
        consiente = campos.pop("consiente_evidencia")
        if consiente and user.consent_evidencia_en is None:
            user.consent_evidencia_en = datetime.now(UTC)
        elif not consiente:
            # Retirar el consentimiento es un derecho y tiene que ser tan fácil como darlo.
            # No borra la evidencia ya subida: para eso está el borrado de cuenta.
            user.consent_evidencia_en = None

    if "consiente_ia" in campos:
        consiente = campos.pop("consiente_ia")
        if consiente and user.consent_ia_en is None:
            user.consent_ia_en = datetime.now(UTC)
        elif not consiente:
            user.consent_ia_en = None

    for campo, valor in campos.items():
        setattr(user, campo, valor)

    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def cambiar_avatar(
    session: Session, user: User, contenido: bytes, content_type: str, filename: str
) -> User:
    try:
        storage.validate_avatar(content_type, len(contenido))
    except ValueError as exc:
        raise BadRequestError(str(exc), code="avatar_invalido") from exc

    anterior = user.avatar_key
    clave = storage.build_avatar_key(user.id, filename)
    storage.upload_bytes(clave, contenido, content_type)
    user.avatar_key = clave
    session.add(user)
    session.commit()
    session.refresh(user)

    # Después de guardar la clave nueva: si el borrado del anterior falla, sobra un objeto
    # huérfano; si fallara antes, el usuario se quedaría sin avatar y con la fila apuntando
    # a un objeto que ya no existe.
    if anterior:
        try:
            storage.delete_object(anterior)
        except Exception:  # noqa: BLE001
            logger.warning("No se pudo borrar el avatar anterior", extra={"key": anterior})
    return user


def _exigir_prueba_de_identidad(session: Session, user: User, datos: AccountDeleteRequest) -> None:
    """Volver a demostrar quién eres antes de algo irreversible.

    No protege de un desconocido —para llegar aquí ya hace falta una sesión válida— sino
    del portátil que se ha quedado abierto y de la pestaña que alguien encuentra puesta.

    Las dos pruebas valen lo mismo porque son la misma: que quien está delante controla la
    credencial con la que se entra a esta cuenta. Cuál toca lo decide la cuenta, no quien
    pide el borrado: con contraseña se pide la contraseña, y solo si no hay ninguna se
    acepta el vaivén de Google. Al revés —dejar elegir— quien tuviera las dos podría
    saltarse la que no conoce.
    """
    if user.password_hash is not None:
        if not datos.password or not verify_password(datos.password, user.password_hash):
            raise UnauthorizedError("La contraseña no es correcta", code="password_incorrecta")
        return

    if user.google_sub is not None:
        if not datos.google_code or not datos.google_state or not datos.google_state_esperado:
            raise UnauthorizedError(
                "Confirma con Google antes de borrar la cuenta", code="falta_confirmacion"
            )
        google_service.confirmar_identidad(
            session, user, datos.google_code, datos.google_state, datos.google_state_esperado
        )
        return

    # Ni contraseña ni Google no debería ocurrir: toda cuenta se crea con una de las dos.
    # Si ocurre, es un dato corrupto y lo que no se puede hacer es borrar sin comprobar
    # nada.
    logger.error("Cuenta sin ninguna forma de acceso", extra={"user_id": user.id})
    raise BadRequestError(
        "Esta cuenta no tiene forma de confirmarse. Escríbenos y la borramos nosotros.",
        code="sin_forma_de_confirmar",
    )


def borrar_cuenta(session: Session, user: User, datos: AccountDeleteRequest) -> None:
    """Borrado en cascada real: objetos del bucket **y** filas (ADR-007).

    El orden importa. Los objetos primero: si se borrase la fila y luego fallase el
    bucket, quedarían fotos personales sin ninguna referencia que diga a quién pertenecen
    ni cómo localizarlas.
    """
    _exigir_prueba_de_identidad(session, user, datos)

    user_id = user.id
    for prefijo in storage.user_prefixes(user_id):
        try:
            storage.delete_prefix(prefijo)
        except Exception as exc:  # noqa: BLE001
            logger.error("Fallo al borrar objetos del bucket", extra={"prefix": prefijo})
            raise BadRequestError(
                "No se ha podido completar el borrado. Inténtalo de nuevo en unos minutos.",
                code="borrado_incompleto",
            ) from exc

    auth_service.revocar_todas_las_sesiones(session, user_id)
    session.delete(user)
    session.commit()
    logger.info("Cuenta borrada", extra={"user_id": user_id})
