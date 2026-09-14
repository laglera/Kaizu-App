"""Clanes: fundar, entrar por enlace, ver el día del grupo y aplaudir (Fase 3)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, UnblockedUser
from app.core.config import settings
from app.models.clan import Clan
from app.schemas.auth import MessageResponse
from app.schemas.clan import (
    ClanOut,
    CrearClan,
    EstadoClanOut,
    InvitacionClanOut,
    MiembroOut,
    PreviewClanOut,
    UnirseAClan,
)
from app.services import clanes as clanes_service
from app.services import users as users_service

router = APIRouter(prefix="/clanes", tags=["clanes"])


def _enlace(codigo: str) -> str:
    """El enlace que se comparte. Lo compone el backend porque es quien conoce el origen
    público del frontend; el cliente solo lo copia al portapapeles."""
    return f"{settings.FRONTEND_ORIGIN}/clan/invitacion/{codigo}"


def _a_salida(session: SessionDep, clan: Clan, user) -> ClanOut:  # noqa: ANN001
    filas = clanes_service.miembros(session, clan)
    usuarios = {u.id: u for u in clanes_service.usuarios_del_clan(session, clan)}
    # El distintivo de quien paga (Fase 5). Se resuelve de una vez para todo el clan: una
    # consulta por miembro convertiría esta pantalla en siete.
    return ClanOut(
        id=clan.id,
        nombre=clan.nombre,
        descripcion=clan.descripcion,
        creado_en=clan.creado_en,
        max_miembros=clan.max_miembros,
        num_miembros=len(filas),
        soy_lider=any(m.user_id == user.id and m.es_lider for m in filas),
        miembros=[
            MiembroOut(
                usuario=users_service.a_publico(usuarios[m.user_id]),
                rol=m.rol,
                unido_en=m.unido_en,
            )
            for m in filas
            if m.user_id in usuarios
        ],
    )


@router.get("", response_model=EstadoClanOut)
def estado(session: SessionDep, user: CurrentUser) -> EstadoClanOut:
    clan = clanes_service.clan_de(session, user)
    return EstadoClanOut(clan=_a_salida(session, clan, user) if clan else None)


@router.post("", response_model=InvitacionClanOut, status_code=status.HTTP_201_CREATED)
def crear(datos: CrearClan, session: SessionDep, user: UnblockedUser) -> InvitacionClanOut:
    """Funda el clan y devuelve el enlace para llenarlo. El código solo viaja aquí."""
    _, codigo = clanes_service.crear(session, user, datos.nombre, datos.descripcion)
    return InvitacionClanOut(codigo=codigo, enlace=_enlace(codigo))


@router.post("/invitacion", response_model=InvitacionClanOut)
def rotar_codigo(session: SessionDep, user: CurrentUser) -> InvitacionClanOut:
    """Genera un enlace nuevo e invalida el anterior. Solo el líder."""
    codigo = clanes_service.rotar_codigo(session, user)
    return InvitacionClanOut(codigo=codigo, enlace=_enlace(codigo))


@router.get("/invitacion/{codigo}", response_model=PreviewClanOut)
def previsualizar(codigo: str, session: SessionDep, user: CurrentUser) -> PreviewClanOut:
    """Qué clan hay detrás del enlace.

    Pide sesión por lo mismo que la del compañero: responder a una petición anónima
    convertiría cualquier enlace filtrado en una ficha pública del grupo.
    """
    clan, num = clanes_service.previsualizar(session, codigo)
    return PreviewClanOut(
        nombre=clan.nombre,
        descripcion=clan.descripcion,
        num_miembros=num,
        max_miembros=clan.max_miembros,
        lleno=num >= clan.max_miembros,
    )


@router.post("/unirse", response_model=EstadoClanOut)
def unirse(datos: UnirseAClan, session: SessionDep, user: UnblockedUser) -> EstadoClanOut:
    clanes_service.unirse(session, user, datos.codigo)
    return estado(session, user)


@router.delete("/miembros/yo", status_code=status.HTTP_200_OK, response_model=MessageResponse)
def salir(session: SessionDep, user: CurrentUser) -> MessageResponse:
    clanes_service.salir(session, user)
    return MessageResponse(detail="Has salido del clan")


@router.delete("/miembros/{miembro_id}", status_code=status.HTTP_204_NO_CONTENT)
def expulsar(miembro_id: int, session: SessionDep, user: CurrentUser) -> None:
    clanes_service.expulsar(session, user, miembro_id)


@router.delete("", status_code=status.HTTP_200_OK, response_model=MessageResponse)
def disolver(session: SessionDep, user: CurrentUser) -> MessageResponse:
    clanes_service.disolver(session, user)
    return MessageResponse(detail="El clan se ha disuelto")
