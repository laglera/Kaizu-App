"""Propuestas de la comunidad para el catálogo (Fase 4, tarea 5).

Los endpoints de resolución viven aquí y no en `admin.py` porque son sobre propuestas, no
sobre moderación de evidencia: son dos colas con dos criterios distintos y mezclarlas
haría que la que tiene consecuencias legales compitiera por atención con la que decide si
un hábito entra en un menú.
"""

from fastapi import APIRouter, status

from app.api.deps import AdminUser, CurrentUser, SessionDep, VerifiedUser
from app.core import game
from app.schemas.habit import HabitTemplateOut
from app.schemas.propuesta import (
    PropuestaCreate,
    PropuestaOut,
    PropuestasOut,
    RechazoRequest,
)
from app.services import propuestas as propuestas_service

router = APIRouter(prefix="/propuestas", tags=["propuestas"])


@router.get("", response_model=PropuestasOut)
def listar(session: SessionDep, user: CurrentUser) -> PropuestasOut:
    abiertas = propuestas_service.abiertas(session, user)
    return PropuestasOut(
        votos_para_destacar=game.PROPOSAL_VOTOS_DESTACADA,
        # Se calcula aquí para que el formulario pueda explicar por qué no está disponible
        # en vez de dejar que el usuario lo descubra al recibir un 409.
        puedo_proponer=not any(p.propuesta.autor_id == user.id for p in abiertas),
        abiertas=[_salida(p) for p in abiertas],
        resueltas=[_salida(p) for p in propuestas_service.resueltas(session, user)],
    )


@router.post("", response_model=PropuestaOut, status_code=status.HTTP_201_CREATED)
def crear(datos: PropuestaCreate, session: SessionDep, user: VerifiedUser) -> PropuestaOut:
    """Proponer exige el correo confirmado, a diferencia de casi todo lo demás: esto
    escribe en una cola pública que otras personas van a leer."""
    propuesta = propuestas_service.crear(session, user, datos)
    return _salida(
        propuestas_service.PropuestaConVotos(
            propuesta=propuesta, votos=1, autor=user.username, he_votado=True
        )
    )


@router.delete("/{propuesta_id}", status_code=status.HTTP_204_NO_CONTENT)
def retirar(propuesta_id: int, session: SessionDep, user: CurrentUser) -> None:
    propuestas_service.retirar(session, user, propuestas_service.get(session, propuesta_id))


@router.post("/{propuesta_id}/voto", status_code=status.HTTP_204_NO_CONTENT)
def votar(propuesta_id: int, session: SessionDep, user: CurrentUser) -> None:
    propuestas_service.votar(session, user, propuestas_service.get(session, propuesta_id))


@router.delete("/{propuesta_id}/voto", status_code=status.HTTP_204_NO_CONTENT)
def quitar_voto(propuesta_id: int, session: SessionDep, user: CurrentUser) -> None:
    propuestas_service.retirar_voto(session, user, propuestas_service.get(session, propuesta_id))


# --- Resolución ---


@router.post("/{propuesta_id}/aprobar", response_model=HabitTemplateOut)
def aprobar(propuesta_id: int, session: SessionDep, admin: AdminUser) -> HabitTemplateOut:
    """Aprobar crea la plantilla y devuelve la entrada del catálogo, que es lo nuevo."""
    propuesta = propuestas_service.get(session, propuesta_id)
    plantilla = propuestas_service.aprobar(session, admin, propuesta)
    return HabitTemplateOut.model_validate(plantilla, from_attributes=True)


@router.post("/{propuesta_id}/rechazar", response_model=PropuestaOut)
def rechazar(
    propuesta_id: int, datos: RechazoRequest, session: SessionDep, admin: AdminUser
) -> PropuestaOut:
    propuesta = propuestas_service.get(session, propuesta_id)
    resuelta = propuestas_service.rechazar(session, admin, propuesta, datos.motivo)
    return _salida(
        propuestas_service.PropuestaConVotos(
            propuesta=resuelta,
            votos=propuestas_service.contar_votos(session, resuelta),
            autor=None,
            he_votado=False,
        )
    )


def _salida(item: propuestas_service.PropuestaConVotos) -> PropuestaOut:
    p = item.propuesta
    return PropuestaOut(
        id=p.id,
        nombre=p.nombre,
        descripcion=p.descripcion,
        categoria=p.categoria,
        criterio_exito=p.criterio_exito,
        tipo_evidencia=p.tipo_evidencia,
        dificultad=p.dificultad,
        metrica_nombre=p.metrica_nombre,
        metrica_unidad=p.metrica_unidad,
        meta_metrica=p.meta_metrica,
        estado=p.estado,
        autor=item.autor,
        votos=item.votos,
        he_votado=item.he_votado,
        destacada=item.destacada,
        motivo_resolucion=p.motivo_resolucion,
        creada_en=p.creada_en,
        resuelta_en=p.resuelta_en,
    )
