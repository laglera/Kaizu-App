"""Suscripción a notificaciones push (Fase 3, tarea 7)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.schemas.push import (
    ClavePublicaOut,
    DesuscribirPush,
    EstadoPushOut,
    SuscribirPush,
)
from app.services import push as push_service

router = APIRouter(prefix="/push", tags=["push"])


@router.get("/clave", response_model=ClavePublicaOut)
def clave_publica() -> ClavePublicaOut:
    """La clave VAPID pública y si el push está configurado.

    No pide sesión: es la clave que va incrustada en el JavaScript de la aplicación, y
    exigir un token para leer algo que se publica en el bundle sería teatro.
    """
    return ClavePublicaOut(activo=push_service.activo(), clave_publica=settings.VAPID_PUBLIC_KEY)


@router.get("", response_model=EstadoPushOut)
def estado(session: SessionDep, user: CurrentUser) -> EstadoPushOut:
    return EstadoPushOut(
        activo=push_service.activo(),
        suscripciones=len(push_service.suscripciones_de(session, user)),
    )


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
def suscribir(datos: SuscribirPush, session: SessionDep, user: CurrentUser) -> None:
    """Registra este navegador para recibir avisos."""
    push_service.suscribir(session, user, datos.endpoint, datos.p256dh, datos.auth)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def desuscribir(datos: DesuscribirPush, session: SessionDep, user: CurrentUser) -> None:
    push_service.desuscribir(session, user, datos.endpoint)
