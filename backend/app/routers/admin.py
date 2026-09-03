"""Panel de moderación mínimo (PROJECT.md Fase 2 §9, DECISIONS.md §6.3).

Lo justo para que exista un camino entre "alguien ha subido algo que no debería" y que
deje de estar visible: la cola, ver la evidencia, aprobar, retirar y suspender.

**No hay endpoint para conceder administrador.** El permiso se da desde la base de datos
con `python -m app.db.grant_admin <email>`. Un endpoint que otorga administradores es un
endpoint que alguien puede llamar por error o forzar; el coste de no tenerlo es una
sentencia SQL las dos veces al año que haga falta.
"""

from dataclasses import asdict

from fastapi import APIRouter, Query

from app.api.deps import AdminUser, SessionDep
from app.core.errors import NotFoundError
from app.models.habit import Habit
from app.models.user import User
from app.schemas.moderation import (
    ColaOut,
    DecisionModeracion,
    EnColaOut,
    ReporteOut,
    SuspensionRequest,
)
from app.schemas.premium import ConversionOut
from app.schemas.user import UserPublic
from app.services import conversion as conversion_service
from app.services import logs as logs_service
from app.services import moderation as moderation_service
from app.services import users as users_service

router = APIRouter(prefix="/admin", tags=["admin"])


def _en_cola(session: SessionDep, log) -> EnColaOut:  # noqa: ANN001
    habit = session.get(Habit, log.habit_id)
    autor = session.get(User, log.user_id)
    return EnColaOut(
        log_id=log.id,
        usuario=autor.username if autor else "(cuenta borrada)",
        habito=habit.nombre if habit else "(hábito borrado)",
        criterio_exito=habit.criterio_exito if habit else "",
        fecha_local=log.fecha_local,
        registrado_en=log.registrado_en,
        tipo_evidencia=log.tipo_evidencia,
        estado=log.estado,
        motivo_revision=log.motivo_revision,
        evidencia_url=logs_service.evidencia_url(log),
        evidencia_texto=log.evidencia_texto,
        nota=log.nota,
        ia_veredicto=log.ia_veredicto,
        ia_motivo=log.ia_motivo,
        reportes=[ReporteOut.model_validate(r, from_attributes=True) for r in log.reportes],
    )


@router.get("/cola", response_model=ColaOut)
def cola(
    session: SessionDep, admin: AdminUser, limite: int = Query(default=50, ge=1, le=200)
) -> ColaOut:
    """Evidencia pendiente de revisar, la más antigua primero."""
    items = moderation_service.cola(session, limite)
    return ColaOut(
        pendientes=moderation_service.contar_pendientes(session),
        items=[_en_cola(session, log) for log in items],
    )


@router.get("/cola/{log_id}", response_model=EnColaOut)
def ver(log_id: int, session: SessionDep, admin: AdminUser) -> EnColaOut:
    return _en_cola(session, moderation_service.get_log(session, log_id))


@router.post("/cola/{log_id}/aprobar", response_model=EnColaOut)
def aprobar(
    log_id: int, datos: DecisionModeracion, session: SessionDep, admin: AdminUser
) -> EnColaOut:
    """La evidencia era válida: vuelve a estado aprobado y los reportes se cierran."""
    log = moderation_service.get_log(session, log_id)
    return _en_cola(session, moderation_service.aprobar(session, admin, log, datos.nota))


@router.post("/cola/{log_id}/rechazar", response_model=EnColaOut)
def rechazar(
    log_id: int, datos: DecisionModeracion, session: SessionDep, admin: AdminUser
) -> EnColaOut:
    """Retira la evidencia: borra el objeto del bucket, revierte el XP y avisa al autor."""
    log = moderation_service.get_log(session, log_id)
    return _en_cola(session, moderation_service.rechazar(session, admin, log, datos.nota))


@router.get("/conversion", response_model=ConversionOut)
def conversion(session: SessionDep, admin: AdminUser) -> ConversionOut:
    """Cuánta gente hay, cuánta paga y cuánta se ha ido en los últimos treinta días.

    Se calcula contra la base de datos y no contra PostHog: la analítica está apagada por
    defecto y puede estarlo el día en que haga falta mirar, y esta pregunta tiene que
    tener respuesta en cualquier despliegue.

    Detrás de `AdminUser` porque son cifras del negocio, no de nadie en particular: no
    hace falta que las vea quien no modera, y una ruta que las expone sin permiso es una
    ruta que acaba en una captura de pantalla.
    """
    return ConversionOut(**asdict(conversion_service.conversion(session)))


@router.post("/usuarios/{username}/suspender", response_model=UserPublic)
def suspender(
    username: str, datos: SuspensionRequest, session: SessionDep, admin: AdminUser
) -> UserPublic:
    objetivo = _buscar(session, username)
    return users_service.a_publico(
        moderation_service.suspender_usuario(session, admin, objetivo, datos.motivo)
    )


@router.delete("/usuarios/{username}/suspender", response_model=UserPublic)
def levantar(username: str, session: SessionDep, admin: AdminUser) -> UserPublic:
    objetivo = _buscar(session, username)
    return users_service.a_publico(moderation_service.levantar_suspension(session, admin, objetivo))


def _buscar(session: SessionDep, username: str) -> User:
    from app.services import auth as auth_service

    encontrado = auth_service.get_by_username(session, username)
    if encontrado is None:
        raise NotFoundError("Ese usuario no existe", code="usuario_no_encontrado")
    return encontrado
