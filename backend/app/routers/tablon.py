"""Tablón del clan: leer, escribir y retirar (Fase 3, tarea 8)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, UnblockedUser
from app.models.user import User
from app.schemas.tablon import EscribirMensaje, MensajeOut, TablonOut
from app.services import clanes as clanes_service
from app.services import tablon as tablon_service
from app.services import users as users_service

router = APIRouter(prefix="/clanes/tablon", tags=["tablón"])


@router.get("", response_model=TablonOut)
def leer(session: SessionDep, user: CurrentUser) -> TablonOut:
    clan, mensajes = tablon_service.leer(session, user)
    membresia = clanes_service.membresia_activa(session, user)
    soy_lider = membresia is not None and membresia.es_lider

    autores = {
        m.autor_id: session.get(User, m.autor_id) for m in mensajes if m.autor_id is not None
    }

    return TablonOut(
        clan_id=clan.id,
        nombre=clan.nombre,
        mensajes=[
            MensajeOut(
                id=m.id,
                autor=(
                    users_service.a_publico(autores[m.autor_id])
                    if m.autor_id and autores.get(m.autor_id)
                    else None
                ),
                # El texto de un mensaje retirado no sale del servidor: enviarlo para que
                # el cliente decida no pintarlo lo deja igualmente en las herramientas del
                # navegador, y entonces retirarlo no habría servido de nada.
                texto=m.texto if m.visible else "",
                creado_en=m.creado_en,
                retirado=not m.visible,
                puedo_retirarlo=m.visible and (m.autor_id == user.id or soy_lider),
            )
            for m in mensajes
        ],
    )


@router.post("", response_model=MensajeOut, status_code=status.HTTP_201_CREATED)
def escribir(datos: EscribirMensaje, session: SessionDep, user: UnblockedUser) -> MensajeOut:
    mensaje = tablon_service.escribir(session, user, datos.texto)
    return MensajeOut(
        id=mensaje.id,
        autor=users_service.a_publico(user),
        texto=mensaje.texto,
        creado_en=mensaje.creado_en,
        retirado=False,
        puedo_retirarlo=True,
    )


@router.delete("/{mensaje_id}", status_code=status.HTTP_204_NO_CONTENT)
def retirar(mensaje_id: int, session: SessionDep, user: CurrentUser) -> None:
    tablon_service.retirar(session, user, mensaje_id)
