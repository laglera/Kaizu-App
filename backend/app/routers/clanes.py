"""Clanes: fundar, entrar por enlace, ver el día del grupo y aplaudir (Fase 3)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, UnblockedUser
from app.core.config import settings
from app.core.errors import ForbiddenError, NotFoundError
from app.models.clan import Clan
from app.models.habit_log import HabitLog
from app.models.reaction import APLAUSO
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.clan import (
    ClanOut,
    CrearClan,
    DiaDelClanOut,
    DiaDeMiembroOut,
    EstadoClanOut,
    InvitacionClanOut,
    MiembroOut,
    PreviewClanOut,
    UnirseAClan,
)
from app.schemas.log import HabitDelDia, HabitLogOut
from app.schemas.social import ReaccionOut
from app.services import clanes as clanes_service
from app.services import habits as habits_service
from app.services import logs as logs_service
from app.services import premium as premium_service
from app.services import reacciones as reacciones_service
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
    mecenas = premium_service.premium_ids(session, list(usuarios))
    return ClanOut(
        id=clan.id,
        nombre=clan.nombre,
        descripcion=clan.descripcion,
        creado_en=clan.creado_en,
        max_miembros=clan.max_miembros,
        num_miembros=len(filas),
        soy_lider=any(m.user_id == user.id and m.es_lider for m in filas),
        jurado_activo=clan.jurado_activo,
        miembros=[
            MiembroOut(
                usuario=users_service.a_publico(usuarios[m.user_id], m.user_id in mecenas),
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


@router.get("/dia", response_model=DiaDelClanOut)
def dia_del_clan(session: SessionDep, user: CurrentUser) -> DiaDelClanOut:
    """El día de cada miembro: qué le tocaba, qué ha cumplido y su evidencia."""
    clan, filas = clanes_service.dia_del_clan(session, user)
    mecenas = premium_service.premium_ids(session, [miembro.id for miembro, *_ in filas])
    por_empezar = {
        miembro.id: habits_service.por_empezar(session, miembro, dia) for miembro, dia, *_ in filas
    }
    return DiaDelClanOut(
        clan_id=clan.id,
        nombre=clan.nombre,
        miembros=[
            DiaDeMiembroOut(
                usuario=users_service.a_publico(miembro, miembro.id in mecenas),
                fecha=dia,
                nivel=miembro.nivel,
                racha_actual=miembro.racha_actual,
                hp_actual=str(miembro.hp_actual),
                hp_max=miembro.hp_max,
                habitos_activos=por_empezar[miembro.id][0],
                empiezan_el=por_empezar[miembro.id][1],
                habitos=[
                    HabitDelDia(
                        habit_id=h.id,
                        nombre=h.nombre,
                        criterio_exito=h.criterio_exito,
                        tipo_evidencia=h.tipo_evidencia,
                        dificultad=str(h.dificultad),
                        metrica_nombre=h.metrica_nombre,
                        metrica_unidad=h.metrica_unidad,
                        log=(
                            HabitLogOut.desde_modelo(
                                log,
                                logs_service.evidencia_url(log),
                                any(
                                    r.user_id == user.id and r.tipo == APLAUSO
                                    for r in log.reacciones
                                ),
                            )
                            if (log := logs.get(h.id)) is not None
                            else None
                        ),
                    )
                    for h in habitos
                ],
            )
            for miembro, dia, habitos, logs in filas
        ],
    )


@router.post("/aplausos/{log_id}", response_model=ReaccionOut)
def aplaudir(log_id: int, session: SessionDep, user: CurrentUser) -> ReaccionOut:
    log, autor = _log_del_clan(session, user, log_id)
    total = reacciones_service.aplaudir(session, user, log, autor)
    return ReaccionOut(habit_log_id=log_id, aplausos=total, he_aplaudido=True)


@router.delete("/aplausos/{log_id}", response_model=ReaccionOut)
def quitar_aplauso(log_id: int, session: SessionDep, user: CurrentUser) -> ReaccionOut:
    log, _ = _log_del_clan(session, user, log_id)
    total = reacciones_service.quitar_aplauso(session, user, log)
    return ReaccionOut(habit_log_id=log_id, aplausos=total, he_aplaudido=False)


def _log_del_clan(session: SessionDep, user, log_id: int):  # noqa: ANN001, ANN202
    """Un registro de alguien del clan, y de nadie más.

    El mismo 404 para "no existe" y "no es de tu clan": distinguirlos permitiría recorrer
    ids para averiguar qué registros existen en el sistema.
    """
    log = session.get(HabitLog, log_id)
    if log is None:
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado")
    autor = session.get(User, log.user_id)
    if autor is None:
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado")
    try:
        clanes_service.exigir_mismo_clan(session, user, autor)
    except (ForbiddenError, NotFoundError) as error:
        # Se traduce a 404 a propósito: un 403 confirmaría que el registro existe.
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado") from error
    return log, autor
