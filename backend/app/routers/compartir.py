"""Compartir la boleta y servirla en público (Fase 3, tarea 6)."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.models.shared_card import SharedCard
from app.schemas.compartir import (
    BoletaCompartidaOut,
    EstadoCompartirOut,
    TarjetaPublicaOut,
)
from app.services import compartir as compartir_service

router = APIRouter(tags=["compartir"])


def _enlace(slug: str) -> str:
    return f"{settings.FRONTEND_ORIGIN}/b/{slug}"


def _a_salida(tarjeta: SharedCard) -> BoletaCompartidaOut:
    return BoletaCompartidaOut(
        slug=tarjeta.slug, enlace=_enlace(tarjeta.slug), creada_en=tarjeta.creada_en
    )


@router.get("/boleta/compartir", response_model=EstadoCompartirOut)
def estado(session: SessionDep, user: CurrentUser) -> EstadoCompartirOut:
    tarjeta = compartir_service.activa_de(session, user)
    return EstadoCompartirOut(compartida=_a_salida(tarjeta) if tarjeta else None)


@router.post(
    "/boleta/compartir", response_model=BoletaCompartidaOut, status_code=status.HTTP_201_CREATED
)
def compartir(session: SessionDep, user: CurrentUser) -> BoletaCompartidaOut:
    """Congela la boleta de hoy en un enlace público y retira el anterior."""
    return _a_salida(compartir_service.compartir(session, user))


@router.delete("/boleta/compartir", status_code=status.HTTP_204_NO_CONTENT)
def revocar(session: SessionDep, user: CurrentUser) -> None:
    compartir_service.revocar(session, user)


@router.get("/publico/boleta/{slug}", response_model=TarjetaPublicaOut)
def publica(slug: str, session: SessionDep) -> TarjetaPublicaOut:
    """La tarjeta que ve cualquiera con el enlace.

    **Es el único endpoint de Kaizu sin sesión**, y por eso no recibe la sesión ni siquiera
    como opcional: nada de lo que devuelve depende de quién pregunte, y aceptar un token
    aquí invitaría a que algún día algo dependiera.
    """
    tarjeta = compartir_service.leer(session, slug)
    return TarjetaPublicaOut(**tarjeta.datos)
