"""Catálogo, CRUD de hábitos y gestión de la lista activa.

Las tres reglas que gobiernan la lista activa (DECISIONS.md §2.4) están aquí y no en el
router, porque son lógica de juego y no de transporte:

1. **Como mucho 5 hábitos activos** (`game.MAX_ACTIVE_HABITS`).
2. **Cooldown de 7 días** para volver a mover un hábito dentro o fuera de la lista.
3. **Los cambios entran en vigor mañana**, nunca hoy: cambiar el hábito difícil por uno
   fácil a las 23:00 no puede salvar el día en curso.

Sobre el mínimo de 3: se comprueba y se informa, pero no se impone al desactivar. Con el
daño normalizado por número de hábitos, tener menos no da ventaja mecánica, y bloquear a
alguien dentro de una lista de hábitos que ya no quiere es la clase de fricción que
termina en desinstalación. El onboarding sí exige llegar a 3 para empezar.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from sqlmodel import Session, col, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game
from app.core.errors import ConflictError, NotFoundError
from app.core.time import local_tomorrow
from app.db.types import utcnow
from app.models.enums import EvidenceType, HabitCategory
from app.models.habit import Habit, HabitTemplate, dias_a_mascara
from app.models.user import User
from app.schemas.habit import (
    ActiveHabitsSummary,
    HabitCreate,
    HabitFromTemplate,
    HabitUpdate,
)

logger = logging.getLogger(__name__)

COOLDOWN = timedelta(days=game.HABIT_CHANGE_COOLDOWN_DAYS)


# --- Catálogo ---


def listar_templates(
    session: Session, categoria: HabitCategory | None = None
) -> list[HabitTemplate]:
    consulta = select(HabitTemplate).where(col(HabitTemplate.activo).is_(True))
    if categoria is not None:
        consulta = consulta.where(HabitTemplate.categoria == categoria)
    return list(
        session.exec(consulta.order_by(col(HabitTemplate.categoria), col(HabitTemplate.orden)))
    )


def get_template(session: Session, template_id: int) -> HabitTemplate:
    plantilla = session.get(HabitTemplate, template_id)
    if plantilla is None or not plantilla.activo:
        raise NotFoundError("Ese hábito del catálogo no existe", code="template_no_encontrada")
    return plantilla


# --- Consultas ---


def listar(session: Session, user: User, incluir_archivados: bool = False) -> list[Habit]:
    consulta = select(Habit).where(Habit.user_id == user.id)
    if not incluir_archivados:
        consulta = consulta.where(col(Habit.archivado_en).is_(None))
    # Activos primero: es el orden en que se leen en el dashboard.
    return list(session.exec(consulta.order_by(col(Habit.activo).desc(), col(Habit.creado_en))))


def get_del_usuario(session: Session, user: User, habit_id: int) -> Habit:
    habit = session.get(Habit, habit_id)
    # Mismo 404 para "no existe" y "es de otra persona": un 403 confirmaría que el id
    # corresponde a un hábito real de alguien.
    if habit is None or habit.user_id != user.id:
        raise NotFoundError("Ese hábito no existe", code="habito_no_encontrado")
    return habit


def contar_activos(session: Session, user: User) -> int:
    return len(
        list(
            session.exec(
                select(Habit).where(
                    Habit.user_id == user.id,
                    col(Habit.activo).is_(True),
                    col(Habit.archivado_en).is_(None),
                )
            )
        )
    )


def por_empezar(session: Session, usuario: User, dia: date) -> tuple[int, date | None]:
    """Cuántos hábitos activos tiene y cuándo empieza a contar el primero que aún no cuenta.

    Es lo que explica un día sin hábitos que ver: no es lo mismo no haber elegido ninguno
    que haberlos elegido hoy —un hábito cuenta desde el día siguiente— o tener el día
    libre. Sin distinguirlo, la pareja y el clan leen «no le toca» de quien acaba de empezar.
    """
    activos = [h for h in listar(session, usuario) if h.activo]
    inicios = [h.activo_desde for h in activos if h.activo_desde and h.activo_desde > dia]
    return len(activos), min(inicios, default=None)


def resumen_activos(session: Session, user: User) -> ActiveHabitsSummary:
    activos = contar_activos(session, user)
    sin_evidencia = contar_activos_sin_evidencia(session, user)
    return ActiveHabitsSummary(
        activos=activos,
        minimo=game.MIN_ACTIVE_HABITS,
        maximo=game.MAX_ACTIVE_HABITS,
        puede_activar_mas=activos < game.MAX_ACTIVE_HABITS,
        cumple_minimo=activos >= game.MIN_ACTIVE_HABITS,
        sin_evidencia=sin_evidencia,
        max_sin_evidencia=game.MAX_ACTIVE_SIN_EVIDENCIA,
    )


def cooldown_hasta(habit: Habit) -> datetime | None:
    """Cuándo se podrá volver a activar o desactivar. `None` si ya se puede.

    Se expone en la respuesta para que la interfaz deshabilite el botón con la fecha, en
    lugar de dejar que el usuario descubra la regla al recibir un 409.
    """
    if habit.cambio_activacion_en is None:
        return None
    limite = habit.cambio_activacion_en + COOLDOWN
    return limite if limite > utcnow() else None


def _exigir_cooldown_cumplido(habit: Habit) -> None:
    limite = cooldown_hasta(habit)
    if limite is not None:
        raise ConflictError(
            f"Este hábito no se puede mover hasta el {limite.date().isoformat()}: "
            f"los cambios tienen {game.HABIT_CHANGE_COOLDOWN_DAYS} días de espera.",
            code="cooldown_activo",
        )


# --- Creación ---


def crear_custom(session: Session, user: User, datos: HabitCreate) -> Habit:
    habit = Habit(
        user_id=user.id,
        nombre=datos.nombre.strip(),
        descripcion=datos.descripcion,
        criterio_exito=datos.criterio_exito.strip(),
        tipo_evidencia=datos.tipo_evidencia,
        dificultad=datos.dificultad,
        frecuencia=datos.frecuencia,
        dias_programados=datos.mascara_dias,
        metrica_nombre=datos.metrica_nombre,
        metrica_unidad=datos.metrica_unidad,
        meta_metrica=datos.meta_metrica,
    )
    return _guardar_nuevo(session, user, habit, activar=datos.activar, origen="custom")


def crear_desde_template(session: Session, user: User, datos: HabitFromTemplate) -> Habit:
    plantilla = get_template(session, datos.template_id)
    # Lo que el usuario no personaliza se hereda; los valores de la plantilla se copian en
    # lugar de leerse por referencia, para que retocar el catálogo no cambie hábitos que
    # la gente ya tiene configurados y en marcha.
    habit = Habit(
        user_id=user.id,
        template_id=plantilla.id,
        nombre=(datos.nombre or plantilla.nombre).strip(),
        descripcion=datos.descripcion or plantilla.descripcion,
        criterio_exito=(datos.criterio_exito or plantilla.criterio_exito).strip(),
        tipo_evidencia=datos.tipo_evidencia or plantilla.tipo_evidencia,
        dificultad=datos.dificultad or plantilla.dificultad,
        frecuencia=datos.frecuencia,
        dias_programados=datos.mascara_dias,
        metrica_nombre=datos.metrica_nombre or plantilla.metrica_nombre,
        metrica_unidad=datos.metrica_unidad or plantilla.metrica_unidad,
        meta_metrica=datos.meta_metrica or plantilla.meta_metrica,
    )
    return _guardar_nuevo(session, user, habit, activar=datos.activar, origen=plantilla.slug)


def _guardar_nuevo(session: Session, user: User, habit: Habit, activar: bool, origen: str) -> Habit:
    if activar:
        # Se comprueba antes de insertar: crear el hábito y fallar al activarlo dejaría al
        # usuario con una fila inactiva que no ha pedido.
        _exigir_hueco_en_la_lista(session, user)
        _exigir_hueco_sin_evidencia(session, user, habit)

    session.add(habit)
    session.commit()
    session.refresh(habit)

    if activar:
        _marcar_activo(session, habit, user)

    capture(
        Event.HABIT_CREATED,
        str(user.id),
        {"origen": origen, "dificultad": str(habit.dificultad), "activo": habit.activo},
    )
    return habit


def _exigir_hueco_en_la_lista(session: Session, user: User) -> None:
    if contar_activos(session, user) >= game.MAX_ACTIVE_HABITS:
        raise ConflictError(
            f"Ya tienes {game.MAX_ACTIVE_HABITS} hábitos activos, el máximo. "
            "Desactiva uno antes de añadir otro.",
            code="limite_activos",
        )


def contar_activos_sin_evidencia(session: Session, user: User) -> int:
    return len(
        list(
            session.exec(
                select(Habit).where(
                    Habit.user_id == user.id,
                    col(Habit.activo).is_(True),
                    col(Habit.archivado_en).is_(None),
                    Habit.tipo_evidencia == EvidenceType.CHECKBOX,
                )
            )
        )
    )


def _exigir_hueco_sin_evidencia(session: Session, user: User, habit: Habit) -> None:
    """Como mucho un hábito activo puede marcarse sin demostrar nada (ADR-028).

    Con tres a cinco activos, uno es la válvula para lo que no se puede fotografiar sin
    montar un teatro; dos ya convierte el producto en una lista de tareas, que es
    exactamente de lo que se diferencia.
    """
    if habit.tipo_evidencia is not EvidenceType.CHECKBOX:
        return
    if contar_activos_sin_evidencia(session, user) >= game.MAX_ACTIVE_SIN_EVIDENCIA:
        raise ConflictError(
            "Solo puedes tener un hábito activo sin evidencia. Los demás se demuestran.",
            code="limite_sin_evidencia",
        )


# --- Edición ---


def actualizar(session: Session, user: User, habit: Habit, datos: HabitUpdate) -> Habit:
    campos = datos.model_dump(exclude_unset=True)
    if habit.archivado:
        raise ConflictError("Un hábito archivado no se puede editar", code="habito_archivado")

    # El límite de un hábito sin evidencia se comprobaba al crear y al activar, pero no
    # aquí: editando los activos uno a uno, la lista entera se quedaba sin demostrar nada.
    # Se mira antes de tocar el hábito, porque con el cambio ya aplicado la sesión lo
    # vuelca al contar y el propio hábito ocuparía el hueco que se está comprobando.
    if (
        habit.activo
        and campos.get("tipo_evidencia") is EvidenceType.CHECKBOX
        and habit.tipo_evidencia is not EvidenceType.CHECKBOX
        and contar_activos_sin_evidencia(session, user) >= game.MAX_ACTIVE_SIN_EVIDENCIA
    ):
        raise ConflictError(
            "Solo puedes tener un hábito activo sin evidencia. Los demás se demuestran.",
            code="limite_sin_evidencia",
        )

    if "dias_programados" in campos:
        dias = campos.pop("dias_programados")
        habit.dias_programados = dias_a_mascara(dias) if dias else habit.dias_programados

    for campo, valor in campos.items():
        setattr(habit, campo, valor)

    if bool(habit.metrica_nombre) != bool(habit.metrica_unidad):
        raise ConflictError(
            "La métrica necesita nombre y unidad, o ninguno de los dos", code="metrica_incompleta"
        )
    # Quitar la métrica se lleva por delante su objetivo: una meta de "30" sin saber de qué
    # es sobrevive en la base de datos y reaparece el día que se vuelva a poner una métrica
    # distinta, midiendo otra cosa.
    if not habit.metrica_nombre:
        habit.meta_metrica = None

    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


# --- Lista activa ---


def activar(session: Session, user: User, habit: Habit) -> Habit:
    if habit.archivado:
        raise ConflictError("Ese hábito está archivado", code="habito_archivado")
    if habit.activo:
        raise ConflictError("Ese hábito ya está activo", code="ya_activo")
    _exigir_hueco_en_la_lista(session, user)
    _exigir_hueco_sin_evidencia(session, user, habit)
    _exigir_cooldown_cumplido(habit)
    return _marcar_activo(session, habit, user)


def _marcar_activo(session: Session, habit: Habit, user: User) -> Habit:
    habit.activo = True
    habit.activo_desde = local_tomorrow(user.timezone)
    habit.inactivo_desde = None
    habit.cambio_activacion_en = utcnow()
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


def desactivar(session: Session, user: User, habit: Habit) -> Habit:
    if not habit.activo:
        raise ConflictError("Ese hábito no está activo", code="no_activo")
    _exigir_cooldown_cumplido(habit)
    habit.activo = False
    # Sigue contando hoy: la baja empieza mañana, igual que el alta.
    habit.inactivo_desde = local_tomorrow(user.timezone)
    habit.cambio_activacion_en = utcnow()
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


def archivar(session: Session, user: User, habit: Habit) -> Habit:
    """Archivar es la única forma de "borrar" un hábito.

    Exige que esté inactivo, y eso no es una comodidad de implementación: si se pudiera
    archivar un hábito activo, archivar sería la puerta trasera del cooldown.

    No se borra la fila porque la boleta de 30 días de Fase 2 lee el histórico, y un
    hábito que desaparece hace que ese resumen mienta sobre lo que pasó (DECISIONS.md §4.3).
    """
    if habit.activo:
        raise ConflictError(
            "Desactiva el hábito antes de archivarlo", code="archivar_habito_activo"
        )
    if habit.archivado:
        return habit
    habit.archivado_en = utcnow()
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


def desarchivar(session: Session, habit: Habit) -> Habit:
    habit.archivado_en = None
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit
