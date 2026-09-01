"""Clasificación de la temporada y resultado de la anterior (Fase 3)."""

from fastapi import APIRouter
from sqlmodel import col, select

from app.api.deps import CurrentUser, SessionDep
from app.models.season import Season, SeasonEntry
from app.schemas.liga import ClasificacionOut, PuestoOut, ResultadoTemporadaOut
from app.services import ligas as ligas_service
from app.services import users as users_service

router = APIRouter(prefix="/liga", tags=["liga"])


@router.get("", response_model=ClasificacionOut)
def clasificacion(session: SessionDep, user: CurrentUser) -> ClasificacionOut:
    """La tabla de la división de esta persona en la temporada en curso.

    Inscribe al usuario si aún no competía: entrar en la pantalla es la señal de que
    quiere competir, y pedirle además que pulse "unirme" sería un trámite sin decisión.
    """
    temporada = ligas_service.temporada_actual(session)
    entrada = ligas_service.inscripcion(session, user, temporada)
    filas = ligas_service.clasificacion(session, temporada, entrada.division)
    suben, bajan = ligas_service.cupos(len(filas))

    puestos = [
        PuestoOut(
            posicion=posicion,
            usuario=users_service.a_publico(usuario),
            xp=xp,
            soy_yo=usuario.id == user.id,
        )
        for posicion, (usuario, xp) in enumerate(filas, start=1)
    ]
    mio = next((p for p in puestos if p.soy_yo), None)

    return ClasificacionOut(
        temporada=temporada.numero,
        inicio=temporada.inicio,
        fin=temporada.fin,
        abierta=temporada.abierta,
        division=entrada.division,
        mi_posicion=mio.posicion if mio else None,
        mi_xp=mio.xp if mio else 0,
        suben=suben,
        bajan=bajan,
        puestos=puestos,
    )


@router.get("/anterior", response_model=ResultadoTemporadaOut | None)
def anterior(session: SessionDep, user: CurrentUser) -> ResultadoTemporadaOut | None:
    """Cómo acabó la última temporada cerrada. `null` si aún no ha competido en ninguna."""
    entrada = session.exec(
        select(SeasonEntry)
        .join(Season, col(SeasonEntry.season_id) == col(Season.id))
        .where(SeasonEntry.user_id == user.id, col(Season.cerrada_en).is_not(None))
        .order_by(col(Season.numero).desc())
    ).first()
    if entrada is None:
        return None

    temporada = session.get(Season, entrada.season_id)
    return ResultadoTemporadaOut(
        temporada=temporada.numero if temporada else 0,
        division=entrada.division,
        posicion=entrada.posicion,
        xp_final=entrada.xp_final,
        movimiento=entrada.movimiento,
    )
