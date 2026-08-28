"""Dependencias compartidas por los routers.

`current_user` valida el access token contra la base de datos en cada request. Podría
confiar solo en la firma del JWT y ahorrarse la consulta, pero entonces una cuenta
borrada seguiría teniendo acceso durante los 30 minutos de vida del token, y el resto de
endpoints necesita el objeto `User` de todas formas.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.session import get_session
from app.models.enums import AccountStatus
from app.models.user import User
from app.services import auth as auth_service

# `auto_error=False`: sin esto FastAPI responde 403 cuando falta la cabecera, y lo que
# corresponde a una petición sin credenciales es 401.
bearer = HTTPBearer(auto_error=False, description="Access token JWT")

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(
    session: SessionDep,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> User:
    if credenciales is None:
        raise UnauthorizedError("Falta el token de acceso", code="sin_token")
    user = auth_service.usuario_desde_access_token(session, credenciales.credentials)
    if user is None:
        raise UnauthorizedError("Token no válido o caducado", code="token_invalido")
    # La suspensión por moderación corta el acceso entero, no solo las acciones de juego:
    # a diferencia del bloqueo por HP 0, no hay nada que el usuario pueda hacer desde
    # dentro para levantarla (DECISIONS.md §6.3).
    if user.suspendido:
        raise ForbiddenError(
            user.motivo_suspension or "Tu cuenta está suspendida", code="cuenta_suspendida"
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_verified_user(user: CurrentUser) -> User:
    """Usuario con el correo confirmado.

    En Fase 1 `REQUIRE_VERIFIED_EMAIL` está desactivado y esto no bloquea a nadie: el
    usuario recién registrado tiene que poder elegir sus hábitos sin salir a buscar un
    correo. La dependencia existe ya para que la subida de evidencia de Fase 2 la use sin
    tener que repartir la comprobación por los endpoints.
    """
    if settings.REQUIRE_VERIFIED_EMAIL and not user.email_verificado:
        raise ForbiddenError("Confirma tu correo para continuar", code="email_no_verificado")
    return user


VerifiedUser = Annotated[User, Depends(get_verified_user)]


def get_unblocked_user(user: VerifiedUser) -> User:
    """Usuario no bloqueado por HP 0.

    **Registrar hábitos no pasa por aquí, a propósito.** La salida del bloqueo es completar
    un día entero (DECISIONS.md §2.1); si esta dependencia guardase la subida de evidencia,
    el bloqueo sería una trampa sin salida y el usuario solo podría borrar la cuenta.

    Lo que sí bloquea son las funciones que no hacen falta para recuperarse: emparejarse
    con alguien, comprar en la tienda y pedir días de descanso. Perder el acceso a lo
    accesorio es lo que hace que el bloqueo se note; perder el acceso a lo esencial es lo
    que hace que se desinstale.
    """
    if user.estado_cuenta is AccountStatus.BLOQUEADA:
        raise ForbiddenError(
            "Tu cuenta está bloqueada: completa un día entero para recuperarla",
            code="cuenta_bloqueada",
        )
    return user


UnblockedUser = Annotated[User, Depends(get_unblocked_user)]


def get_admin_user(user: CurrentUser) -> User:
    """Usuario con acceso a la cola de moderación.

    Deriva de `CurrentUser` y no de `VerifiedUser`: el permiso lo concede la base de datos
    a mano, y encadenarlo a una verificación de correo que un administrador puede no tener
    hecha solo produce un 403 que nadie sabe explicar.
    """
    if not user.es_admin:
        raise ForbiddenError("No tienes acceso a la moderación", code="no_admin")
    return user


AdminUser = Annotated[User, Depends(get_admin_user)]
