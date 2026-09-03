"""La suscripción premium: qué incluye, qué no, y el tema de color (Fase 5, tarea 1).

El cobro no está aquí. Este router responde a "qué es esto y qué tengo yo"; abrir la
pasarela y recibir sus avisos vive en `routers/facturacion.py`, porque son dos cosas con
riesgos distintos: esto se lee con una sesión normal y aquello valida firmas.
"""

from dataclasses import asdict

from fastapi import APIRouter

from app.analytics.client import capture
from app.analytics.events import Event
from app.api.deps import CurrentUser, SessionDep
from app.core.premium import BENEFICIOS, NO_INCLUIDO
from app.models.enums import TemaInterfaz
from app.schemas.premium import (
    BeneficioOut,
    PrecioOut,
    PremiumOut,
    RechazadoOut,
    SuscripcionOut,
    TemaIn,
)
from app.schemas.user import UserMe
from app.services import facturacion as facturacion_service
from app.services import premium as premium_service
from app.services import users as users_service

router = APIRouter(prefix="/premium", tags=["premium"])


@router.get("", response_model=PremiumOut)
def estado(session: SessionDep, user: CurrentUser) -> PremiumOut:
    """Todo lo que la pantalla necesita, incluida la lista de lo que no se vende.

    `no_incluido` viaja siempre, también a quien ya paga: la promesa de que premium no
    compra ventaja de juego solo sirve si se puede leer después de haber pagado.
    """
    suscripcion = premium_service.suscripcion_de(session, user)
    activa = premium_service.activa(suscripcion)
    # La cabecera del embudo: cuánta gente llega a ver la oferta (Fase 5, tarea 4).
    capture(Event.PREMIUM_VISTO, str(user.id), {"premium": activa})
    return PremiumOut(
        disponible=facturacion_service.disponible(),
        premium=activa,
        suscripcion=(
            SuscripcionOut.model_validate(suscripcion, from_attributes=True)
            if suscripcion
            else None
        ),
        precios=[PrecioOut(**asdict(p)) for p in facturacion_service.precios()],
        beneficios=[BeneficioOut(**asdict(b)) for b in BENEFICIOS],
        no_incluido=[RechazadoOut(**asdict(r)) for r in NO_INCLUIDO],
        tema=premium_service.tema_efectivo(user, activa),
        temas=list(TemaInterfaz),
    )


@router.put("/tema", response_model=UserMe)
def cambiar_tema(datos: TemaIn, session: SessionDep, user: CurrentUser) -> UserMe:
    actualizado = premium_service.cambiar_tema(session, user, datos.tema)
    return users_service.a_privado(session, actualizado)
