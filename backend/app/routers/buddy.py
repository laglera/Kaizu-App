"""Compañero: invitación, aceptación, su día y los aplausos (DECISIONS.md §5)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, UnblockedUser
from app.core.config import settings
from app.core.errors import NotFoundError
from app.models.habit_log import HabitLog
from app.models.reaction import APLAUSO
from app.schemas.auth import MessageResponse
from app.schemas.log import HabitDelDia, HabitLogOut
from app.schemas.social import (
    AceptarInvitacion,
    BuddyEstadoOut,
    DiaDelCompaneroOut,
    InvitacionOut,
    InvitacionPendienteOut,
    InvitacionPreviewOut,
    ReaccionOut,
)
from app.services import buddy as buddy_service
from app.services import habits as habits_service
from app.services import logs as logs_service
from app.services import users as users_service

router = APIRouter(prefix="/buddy", tags=["buddy"])


def _enlace(codigo: str) -> str:
    """El enlace que el usuario comparte. Lo compone el backend porque es quien conoce el
    origen público del frontend; el cliente solo lo copia al portapapeles."""
    return f"{settings.FRONTEND_ORIGIN}/companero/invitacion/{codigo}"


@router.get("", response_model=BuddyEstadoOut)
def estado(session: SessionDep, user: CurrentUser) -> BuddyEstadoOut:
    relacion = buddy_service.relacion_activa(session, user)
    companero = buddy_service.companero_actual(session, user)
    pendiente = buddy_service.invitacion_pendiente(session, user)
    return BuddyEstadoOut(
        estado=relacion.estado if relacion else None,
        companero=users_service.a_publico(companero) if companero else None,
        desde=relacion.aceptada_en if relacion else None,
        invitacion_pendiente=(
            InvitacionPendienteOut(creada_en=pendiente.creada_en, expira_en=pendiente.expira_en)
            if pendiente
            else None
        ),
    )


@router.post("/invitacion", response_model=InvitacionOut, status_code=status.HTTP_201_CREATED)
def invitar(session: SessionDep, user: UnblockedUser) -> InvitacionOut:
    """Genera el enlace de invitación. El código en claro solo viaja en esta respuesta."""
    invitacion, codigo = buddy_service.invitar(session, user)
    return InvitacionOut(codigo=codigo, enlace=_enlace(codigo), expira_en=invitacion.expira_en)


@router.delete("/invitacion", status_code=status.HTTP_204_NO_CONTENT)
def cancelar_invitacion(session: SessionDep, user: CurrentUser) -> None:
    buddy_service.cancelar_invitacion(session, user)


@router.get("/invitacion/{codigo}", response_model=InvitacionPreviewOut)
def previsualizar(codigo: str, session: SessionDep, user: CurrentUser) -> InvitacionPreviewOut:
    """Quién invita, antes de aceptar.

    Pide sesión: quien abre el enlace tiene que tener cuenta para poder emparejarse, y
    devolver el nombre de alguien a una petición anónima convierte cualquier enlace
    filtrado en una consulta de perfiles.
    """
    solicitante, invitacion = buddy_service.previsualizar(session, codigo)
    return InvitacionPreviewOut(
        solicitante=users_service.a_publico(solicitante), expira_en=invitacion.expira_en
    )


@router.post("/aceptar", response_model=BuddyEstadoOut)
def aceptar(datos: AceptarInvitacion, session: SessionDep, user: UnblockedUser) -> BuddyEstadoOut:
    buddy_service.aceptar(session, user, datos.codigo)
    return estado(session, user)


@router.delete("", status_code=status.HTTP_200_OK, response_model=MessageResponse)
def terminar(session: SessionDep, user: CurrentUser) -> MessageResponse:
    buddy_service.terminar(session, user)
    return MessageResponse(detail="Ya no tenéis pareja")


@router.get("/dia", response_model=DiaDelCompaneroOut)
def dia_del_companero(session: SessionDep, user: CurrentUser) -> DiaDelCompaneroOut:
    """El día del compañero: qué le tocaba, qué ha cumplido y su evidencia."""
    companero, dia, habitos, logs = buddy_service.dia_del_companero(session, user)
    activos, empiezan_el = habits_service.por_empezar(session, companero, dia)
    return DiaDelCompaneroOut(
        habitos_activos=activos,
        empiezan_el=empiezan_el,
        companero=users_service.a_publico(companero),
        fecha=dia,
        hp_actual=str(companero.hp_actual),
        hp_max=companero.hp_max,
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
                        any(r.user_id == user.id and r.tipo == APLAUSO for r in log.reacciones),
                    )
                    if (log := logs.get(h.id)) is not None
                    else None
                ),
            )
            for h in habitos
        ],
    )


@router.post("/aplausos/{log_id}", response_model=ReaccionOut)
def aplaudir(log_id: int, session: SessionDep, user: CurrentUser) -> ReaccionOut:
    log = _log_del_companero(session, user, log_id)
    total = buddy_service.aplaudir(session, user, log)
    return ReaccionOut(habit_log_id=log_id, aplausos=total, he_aplaudido=True)


@router.delete("/aplausos/{log_id}", response_model=ReaccionOut)
def quitar_aplauso(log_id: int, session: SessionDep, user: CurrentUser) -> ReaccionOut:
    log = _log_del_companero(session, user, log_id)
    total = buddy_service.quitar_aplauso(session, user, log)
    return ReaccionOut(habit_log_id=log_id, aplausos=total, he_aplaudido=False)


def _log_del_companero(session: SessionDep, user, log_id: int):  # noqa: ANN001, ANN202
    """Un registro que pertenece al compañero, y a nadie más.

    El mismo 404 para "no existe" y "no es de tu compañero": distinguirlos permitiría
    recorrer ids para averiguar qué registros existen en el sistema.
    """
    log = session.get(HabitLog, log_id)
    companero = buddy_service.companero_actual(session, user)
    if log is None or companero is None or log.user_id != companero.id:
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado")
    return log
