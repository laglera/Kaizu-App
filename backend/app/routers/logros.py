"""Insignias: el catálogo con el progreso de cada una (Fase 3)."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.logro import LogroOut, LogrosOut
from app.services import logros as logros_service

router = APIRouter(prefix="/logros", tags=["logros"])


@router.get("", response_model=LogrosOut)
def catalogo(session: SessionDep, user: CurrentUser) -> LogrosOut:
    """Todo el catálogo, desbloqueado o no.

    Evalúa antes de responder: es lo que hace que un logro añadido al catálogo esta semana
    aparezca ya concedido a quien hace meses que cumple la condición, sin migrar nada.
    """
    logros_service.evaluar_silencioso(session, user)

    fechas = {a.slug: a.desbloqueado_en for a in logros_service.desbloqueados(session, user)}
    items = [
        LogroOut(
            slug=logro.slug,
            nombre=logro.nombre,
            descripcion=logro.descripcion,
            desbloqueado=tiene,
            desbloqueado_en=fechas.get(logro.slug),
            progreso=progreso,
            umbral=logro.umbral,
        )
        for logro, tiene, progreso in logros_service.catalogo_con_estado(session, user)
    ]

    return LogrosOut(
        desbloqueados=sum(1 for i in items if i.desbloqueado),
        total=len(items),
        items=items,
    )
