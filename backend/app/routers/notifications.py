"""Avisos in-app. El push llega en Fase 3 (DECISIONS.md §8)."""

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, SessionDep
from app.schemas.social import MarcarLeidas, NotificacionesOut, NotificacionOut
from app.services import notifications as notif_service

router = APIRouter(prefix="/notificaciones", tags=["notificaciones"])


@router.get("", response_model=NotificacionesOut)
def listar(
    session: SessionDep,
    user: CurrentUser,
    solo_no_leidas: bool = Query(default=False),
    limite: int = Query(default=50, ge=1, le=200),
) -> NotificacionesOut:
    avisos = notif_service.listar(session, user, solo_no_leidas, limite)
    return NotificacionesOut(
        no_leidas=notif_service.contar_no_leidas(session, user),
        items=[
            NotificacionOut(
                id=a.id,
                tipo=a.tipo,
                titulo=a.titulo,
                cuerpo=a.cuerpo,
                payload=a.payload,
                creada_en=a.creada_en,
                leida=a.leida,
            )
            for a in avisos
        ],
    )


@router.post("/leidas", response_model=NotificacionesOut)
def marcar_leidas(datos: MarcarLeidas, session: SessionDep, user: CurrentUser) -> NotificacionesOut:
    """Marca como leídas las indicadas, o todas si no se indica ninguna."""
    notif_service.marcar_leidas(session, user, datos.ids)
    return listar(session, user, solo_no_leidas=False, limite=50)
