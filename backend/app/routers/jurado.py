"""Validación por pares: la cola del clan y el voto (Fase 3)."""

from datetime import timedelta

from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.core import game
from app.models.enums import LogStatus
from app.models.habit import Habit
from app.models.user import User
from app.schemas.clan import EstadoClanOut
from app.schemas.jurado import (
    ActivarJurado,
    ColaJurado,
    EmitirVoto,
    EvidenciaAJuzgar,
    ResultadoVoto,
)
from app.services import clanes as clanes_service
from app.services import jurado as jurado_service
from app.services import logs as logs_service
from app.services import users as users_service

router = APIRouter(prefix="/jurado", tags=["jurado"])


@router.get("", response_model=ColaJurado)
def cola(session: SessionDep, user: CurrentUser) -> ColaJurado:
    """Lo que espera el voto de esta persona. Vacío si su clan no valida por pares."""
    clan = clanes_service.clan_de(session, user)
    pendientes = jurado_service.pendientes(session, user)

    items = []
    for log in pendientes:
        autor = session.get(User, log.user_id)
        habito = session.get(Habit, log.habit_id)
        if autor is None or habito is None:
            continue
        items.append(
            EvidenciaAJuzgar(
                habit_log_id=log.id,
                autor=users_service.a_publico(autor),
                habito=habito.nombre,
                criterio_exito=habito.criterio_exito,
                fecha_local=log.fecha_local,
                registrado_en=log.registrado_en,
                caduca_en=log.registrado_en + timedelta(hours=game.JURY_AUTO_APPROVE_HOURS),
                tipo_evidencia=log.tipo_evidencia,
                evidencia_texto=log.evidencia_texto,
                evidencia_url=logs_service.evidencia_url(log),
                nota=log.nota,
            )
        )

    return ColaJurado(
        activo=bool(clan and clan.jurado_activo),
        pendientes=len(items),
        items=items,
    )


@router.post("/{log_id}/voto", response_model=ResultadoVoto)
def votar(log_id: int, datos: EmitirVoto, session: SessionDep, user: CurrentUser) -> ResultadoVoto:
    """Emite el voto. Si con él hay veredicto, la evidencia se resuelve en el acto."""
    log = jurado_service.get_log_juzgable(session, user, log_id)
    resuelto = jurado_service.votar(session, user, log, datos.voto, datos.motivo)

    resuelta = resuelto.estado is not LogStatus.EN_REVISION
    return ResultadoVoto(
        habit_log_id=log_id,
        resuelta=resuelta,
        veredicto=str(resuelto.estado) if resuelta else None,
    )


@router.post("/activar", response_model=EstadoClanOut)
def activar(datos: ActivarJurado, session: SessionDep, user: CurrentUser) -> EstadoClanOut:
    """Enciende o apaga el jurado del clan. Solo el líder."""
    from app.routers.clanes import _a_salida

    clan = jurado_service.activar(session, user, datos.activo)
    return EstadoClanOut(clan=_a_salida(session, clan, user))
