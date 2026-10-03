"""La agenda por días (ADR-045).

Con `CurrentUser` y no `UnblockedUser`: la agenda no es parte del juego, así que quedarse
sin vida no la cierra. Bloquear también la lista de la compra sería castigar algo que no
tiene nada que ver con lo que se ha fallado.
"""

from datetime import date

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.models.agenda import TareaAgendada
from app.schemas.agenda import AgendarTarea, MarcarTarea, TareaAgendadaOut
from app.services import agenda as agenda_service

router = APIRouter(prefix="/agenda", tags=["agenda"])


def _salida(tarea: TareaAgendada) -> TareaAgendadaOut:
    return TareaAgendadaOut(id=tarea.id, fecha=tarea.fecha, texto=tarea.texto, hecha=tarea.hecha)


@router.get("", response_model=list[TareaAgendadaOut])
def listar(
    session: SessionDep,
    user: CurrentUser,
    desde: date = Query(),
    hasta: date = Query(),
) -> list[TareaAgendadaOut]:
    return [_salida(t) for t in agenda_service.listar(session, user, desde, hasta)]


@router.post("", response_model=TareaAgendadaOut, status_code=status.HTTP_201_CREATED)
def agendar(datos: AgendarTarea, session: SessionDep, user: CurrentUser) -> TareaAgendadaOut:
    return _salida(agenda_service.agendar(session, user, datos.fecha, datos.texto))


@router.patch("/{tarea_id}", response_model=TareaAgendadaOut)
def marcar(
    tarea_id: int, datos: MarcarTarea, session: SessionDep, user: CurrentUser
) -> TareaAgendadaOut:
    return _salida(agenda_service.marcar(session, user, tarea_id, datos.hecha))


@router.delete("/{tarea_id}", status_code=status.HTTP_204_NO_CONTENT)
def quitar(tarea_id: int, session: SessionDep, user: CurrentUser) -> None:
    agenda_service.quitar(session, user, tarea_id)
