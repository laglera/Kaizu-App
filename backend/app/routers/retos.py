"""Retos entre amigos: crear, aceptar por enlace y seguir el marcador (Fase 3)."""

from datetime import timedelta

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, UnblockedUser
from app.core import game
from app.core.config import settings
from app.core.errors import NotFoundError
from app.models.challenge import Challenge
from app.models.habit import Habit
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.reto import (
    AceptarReto,
    CrearReto,
    EstadoRetosOut,
    InvitacionRetoOut,
    LadoDelReto,
    PreviewRetoOut,
    RetoOut,
)
from app.services import retos as retos_service
from app.services import users as users_service

router = APIRouter(prefix="/retos", tags=["retos"])


def _enlace(codigo: str) -> str:
    return f"{settings.FRONTEND_ORIGIN}/retos/invitacion/{codigo}"


def _lado(session: SessionDep, reto: Challenge, user_id: int | None) -> LadoDelReto | None:
    if user_id is None:
        return None
    persona = session.get(User, user_id)
    habito_id = reto.habito_de(user_id)
    habito = session.get(Habit, habito_id) if habito_id else None
    if persona is None or habito is None:
        return None
    return LadoDelReto(
        usuario=users_service.a_publico(persona),
        habito=habito.nombre,
        dias_cumplidos=retos_service.dias_cumplidos(session, reto, user_id),
    )


def _a_salida(session: SessionDep, reto: Challenge, user: User) -> RetoOut:
    yo = _lado(session, reto, user.id)
    return RetoOut(
        id=reto.id,
        titulo=reto.titulo,
        dias=reto.dias,
        estado=reto.estado,
        inicio=reto.inicio,
        fin=reto.fin,
        yo=yo,
        rival=_lado(session, reto, reto.rival_de(user.id)),
        ganador_id=reto.ganador_id,
        soy_el_ganador=reto.ganador_id == user.id,
    )


@router.get("", response_model=EstadoRetosOut)
def estado(session: SessionDep, user: CurrentUser) -> EstadoRetosOut:
    activos = retos_service.activos_de(session, user)
    abierta = retos_service.invitacion_abierta(session, user)
    return EstadoRetosOut(
        activo=_a_salida(session, activos[0], user) if activos else None,
        # Sin el código: ya se entregó una vez, y devolverlo en cada lectura lo dejaría en
        # el historial de cualquiera que abra las herramientas del navegador.
        invitacion_abierta=(
            InvitacionRetoOut(
                codigo="",
                enlace="",
                expira_en=abierta.creado_en
                + timedelta(hours=game.CHALLENGE_INVITE_TTL_HOURS),
            )
            if abierta
            else None
        ),
        historial=[_a_salida(session, r, user) for r in retos_service.historial(session, user)],
    )


@router.post("", response_model=InvitacionRetoOut, status_code=status.HTTP_201_CREATED)
def crear(datos: CrearReto, session: SessionDep, user: UnblockedUser) -> InvitacionRetoOut:
    habito = session.get(Habit, datos.habito_id)
    if habito is None:
        raise NotFoundError("Ese hábito no existe", code="habito_no_encontrado")

    reto, codigo = retos_service.crear(session, user, habito, datos.titulo, datos.dias)
    return InvitacionRetoOut(
        codigo=codigo,
        enlace=_enlace(codigo),
        expira_en=reto.creado_en + timedelta(hours=game.CHALLENGE_INVITE_TTL_HOURS),
    )


@router.delete("/invitacion", status_code=status.HTTP_204_NO_CONTENT)
def cancelar(session: SessionDep, user: CurrentUser) -> None:
    retos_service.cancelar(session, user)


@router.get("/invitacion/{codigo}", response_model=PreviewRetoOut)
def previsualizar(codigo: str, session: SessionDep, user: CurrentUser) -> PreviewRetoOut:
    """Qué reto hay detrás del enlace. Pide sesión, como las demás invitaciones."""
    reto, retador = retos_service.previsualizar(session, codigo)
    habito = session.get(Habit, reto.habito_retador_id)
    return PreviewRetoOut(
        titulo=reto.titulo,
        dias=reto.dias,
        retador=users_service.a_publico(retador),
        habito_del_retador=habito.nombre if habito else "un hábito suyo",
    )


@router.post("/aceptar", response_model=RetoOut)
def aceptar(datos: AceptarReto, session: SessionDep, user: UnblockedUser) -> RetoOut:
    habito = session.get(Habit, datos.habito_id)
    if habito is None:
        raise NotFoundError("Ese hábito no existe", code="habito_no_encontrado")

    reto = retos_service.aceptar(session, user, datos.codigo, habito)
    return _a_salida(session, reto, user)


@router.delete("/{reto_id}", response_model=MessageResponse)
def abandonar(reto_id: int, session: SessionDep, user: CurrentUser) -> MessageResponse:
    """Salirse de un reto en curso. Lo pierde quien se va: si abandonar quedara en empate,
    sería la salida obvia de todo el que va perdiendo."""
    reto = retos_service.get_reto(session, user, reto_id)
    retos_service.abandonar(session, user, reto)
    return MessageResponse(detail="Has dejado el reto")
