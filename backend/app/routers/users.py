"""Perfil del usuario autenticado."""

from fastapi import APIRouter, File, UploadFile, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.core.errors import BadRequestError, NotFoundError
from app.core.ratelimit import consumir
from app.schemas.auth import MessageResponse
from app.schemas.user import AccountDeleteRequest, UserMe, UserPublic, UserUpdate
from app.services import auth as auth_service
from app.services import users as users_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserMe)
def leer_perfil(session: SessionDep, user: CurrentUser) -> UserMe:
    return users_service.a_privado(session, user)


@router.patch("/me", response_model=UserMe)
def actualizar_perfil(datos: UserUpdate, user: CurrentUser, session: SessionDep) -> UserMe:
    actualizado = users_service.actualizar(session, user, datos)
    return users_service.a_privado(session, actualizado)


@router.put("/me/avatar", response_model=UserMe)
async def subir_avatar(
    user: CurrentUser, session: SessionDep, file: UploadFile = File(...)
) -> UserMe:
    # Se lee en memoria porque el límite del avatar son 2 MB. Los vídeos de evidencia de
    # Fase 2 no pueden hacer esto: irán con URL de subida firmada, directos al bucket.
    consumir("subida", f"user:{user.id}")
    contenido = await file.read()
    if len(contenido) > settings.MAX_AVATAR_BYTES:
        raise BadRequestError(
            f"El avatar supera el límite de {settings.MAX_AVATAR_BYTES // (1024 * 1024)} MB",
            code="avatar_demasiado_grande",
        )
    actualizado = users_service.cambiar_avatar(
        session, user, contenido, file.content_type or "", file.filename or "avatar"
    )
    return users_service.a_privado(session, actualizado)


@router.get("/{username}", response_model=UserPublic)
def leer_perfil_publico(username: str, session: SessionDep, user: CurrentUser) -> UserPublic:
    """Perfil visible para otro usuario.

    Ya autenticado en Fase 1 aunque todavía no haya compañeros: un directorio de perfiles
    abierto sin sesión es una lista de usuarios que cualquiera puede recorrer.
    """
    encontrado = auth_service.get_by_username(session, username)
    if encontrado is None:
        raise NotFoundError("Ese usuario no existe", code="usuario_no_encontrado")
    return users_service.a_publico(encontrado)


@router.delete("/me", status_code=status.HTTP_200_OK, response_model=MessageResponse)
def borrar_cuenta(
    datos: AccountDeleteRequest, user: CurrentUser, session: SessionDep
) -> MessageResponse:
    """Borrado definitivo: filas y objetos del bucket (ADR-007)."""
    users_service.borrar_cuenta(session, user, datos.password)
    return MessageResponse(detail="Cuenta borrada")
