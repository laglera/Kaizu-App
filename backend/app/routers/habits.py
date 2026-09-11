"""Catálogo de hábitos y hábitos del usuario."""

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.models.enums import HabitCategory
from app.schemas.habit import (
    ActiveHabitsSummary,
    HabitCreate,
    HabitFromTemplate,
    HabitOut,
    HabitTemplateOut,
    HabitUpdate,
)
from app.services import habits as habits_service

router = APIRouter(tags=["habits"])


def _salida(habit) -> HabitOut:  # noqa: ANN001
    return HabitOut.desde_modelo(habit, habits_service.cooldown_hasta(habit))


# --- Catálogo ---


@router.get("/habit-templates", response_model=list[HabitTemplateOut])
def catalogo(
    session: SessionDep,
    user: CurrentUser,
    categoria: HabitCategory | None = Query(default=None),
) -> list[HabitTemplateOut]:
    return [
        HabitTemplateOut.model_validate(t, from_attributes=True)
        for t in habits_service.listar_templates(session, categoria)
    ]


@router.get("/habit-templates/categorias", response_model=list[str])
def categorias() -> list[str]:
    return [c.value for c in HabitCategory]


# --- Hábitos del usuario ---


@router.get("/habits", response_model=list[HabitOut])
def listar(
    session: SessionDep,
    user: CurrentUser,
    incluir_archivados: bool = Query(default=False),
) -> list[HabitOut]:
    return [_salida(h) for h in habits_service.listar(session, user, incluir_archivados)]


@router.get("/habits/resumen", response_model=ActiveHabitsSummary)
def resumen(session: SessionDep, user: CurrentUser) -> ActiveHabitsSummary:
    """Cuántos hábitos activos hay y cuántos caben: lo que guía el onboarding."""
    return habits_service.resumen_activos(session, user)


@router.post("/habits", response_model=HabitOut, status_code=status.HTTP_201_CREATED)
def crear(datos: HabitCreate, session: SessionDep, user: CurrentUser) -> HabitOut:
    return _salida(habits_service.crear_custom(session, user, datos))


@router.post(
    "/habits/desde-plantilla", response_model=HabitOut, status_code=status.HTTP_201_CREATED
)
def crear_desde_plantilla(
    datos: HabitFromTemplate, session: SessionDep, user: CurrentUser
) -> HabitOut:
    return _salida(habits_service.crear_desde_template(session, user, datos))


@router.get("/habits/{habit_id}", response_model=HabitOut)
def leer(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    return _salida(habits_service.get_del_usuario(session, user, habit_id))


@router.patch("/habits/{habit_id}", response_model=HabitOut)
def actualizar(
    habit_id: int, datos: HabitUpdate, session: SessionDep, user: CurrentUser
) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    return _salida(habits_service.actualizar(session, user, habit, datos))


@router.post("/habits/{habit_id}/activar", response_model=HabitOut)
def activar(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    return _salida(habits_service.activar(session, user, habit))


@router.post("/habits/{habit_id}/desactivar", response_model=HabitOut)
def desactivar(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    return _salida(habits_service.desactivar(session, user, habit))


@router.post("/habits/{habit_id}/archivar", response_model=HabitOut)
def archivar(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    """Archiva en lugar de borrar: el histórico tiene que sobrevivir (DECISIONS.md §4.3)."""
    habit = habits_service.get_del_usuario(session, user, habit_id)
    return _salida(habits_service.archivar(session, user, habit))


@router.post("/habits/{habit_id}/desarchivar", response_model=HabitOut)
def desarchivar(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    return _salida(habits_service.desarchivar(session, habit))
