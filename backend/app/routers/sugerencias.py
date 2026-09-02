"""Ajustes de dificultad propuestos por el sistema (Fase 4, tarea 1).

Tres endpoints y ninguno para "generar": las propuestas las produce el worker una vez por
semana. Un endpoint que las generase al abrir la pantalla convertiría cada visita en un
recorrido del histórico, y haría que la propuesta apareciese o no según cuándo se mire.
"""

from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.core import game
from app.core.errors import NotFoundError
from app.models.habit import Habit
from app.schemas.habit import HabitOut
from app.schemas.sugerencia import SugerenciaOut, SugerenciasOut
from app.services import adaptativo as adaptativo_service
from app.services import habits as habits_service

router = APIRouter(prefix="/sugerencias", tags=["sugerencias"])


@router.get("", response_model=SugerenciasOut)
def listar(session: SessionDep, user: CurrentUser) -> SugerenciasOut:
    """Lo que el sistema propone ahora mismo. Vacío es el estado normal."""
    items = []
    for sugerencia in adaptativo_service.pendientes(session, user):
        habit = session.get(Habit, sugerencia.habit_id)
        if habit is None:  # pragma: no cover — el CASCADE lo hace imposible
            continue
        items.append(_salida(sugerencia, habit))
    return SugerenciasOut(ventana_dias=game.ADAPTIVE_WINDOW_DAYS, items=items)


@router.post("/{sugerencia_id}/aceptar", response_model=HabitOut)
def aceptar(sugerencia_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    """Aplica el ajuste y devuelve el hábito ya cambiado.

    Devuelve el hábito y no la sugerencia porque lo que la pantalla tiene que enseñar
    después es el hábito nuevo: la propuesta, una vez aceptada, deja de importar.
    """
    sugerencia = adaptativo_service.get_del_usuario(session, user, sugerencia_id)
    habit = adaptativo_service.aceptar(session, user, sugerencia)
    return HabitOut.desde_modelo(habit, habits_service.cooldown_hasta(habit))


@router.post("/{sugerencia_id}/descartar", response_model=SugerenciaOut)
def descartar(sugerencia_id: int, session: SessionDep, user: CurrentUser) -> SugerenciaOut:
    sugerencia = adaptativo_service.get_del_usuario(session, user, sugerencia_id)
    habit = session.get(Habit, sugerencia.habit_id)
    if habit is None:  # pragma: no cover — el CASCADE lo hace imposible
        raise NotFoundError("Ese hábito ya no existe", code="habito_no_encontrado")
    return _salida(adaptativo_service.descartar(session, sugerencia), habit)


def _salida(sugerencia, habit: Habit) -> SugerenciaOut:  # noqa: ANN001
    return SugerenciaOut(
        id=sugerencia.id,
        habit_id=habit.id,
        habito=habit.nombre,
        sentido=sugerencia.sentido,
        motivo=sugerencia.motivo,
        titulo=adaptativo_service.titulo(sugerencia, habit),
        texto=adaptativo_service.texto(sugerencia, habit),
        dificultad_actual=sugerencia.dificultad_actual,
        dificultad_nueva=sugerencia.dificultad_nueva,
        meta_actual=sugerencia.meta_actual,
        meta_nueva=sugerencia.meta_nueva,
        metrica_nombre=habit.metrica_nombre,
        metrica_unidad=habit.metrica_unidad,
        ratio_porcentaje=sugerencia.ratio_porcentaje,
        dias_observados=sugerencia.dias_observados,
        creada_en=sugerencia.creada_en,
    )
