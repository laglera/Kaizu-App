"""Abrir la pasarela y escuchar lo que dice (Fase 5, tarea 2).

Tres rutas, y una de ellas es distinta de todas las del proyecto: el webhook es la única
que no tiene sesión detrás y la única que necesita el cuerpo de la petición sin
interpretar, porque la firma se calcula sobre los bytes exactos que mandó Stripe. Un
`BaseModel` de Pydantic aquí volvería a serializar el JSON y la firma dejaría de cuadrar.
"""

import logging
from dataclasses import asdict

from fastapi import APIRouter, Header, Request, Response, status

from app.api.deps import SessionDep, VerifiedUser
from app.billing.client import FirmaInvalidaError
from app.schemas.premium import AltaIn, EnlaceOut, FacturaOut, RenovacionIn, SuscripcionOut
from app.services import facturacion as facturacion_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["facturación"])


@router.post("/premium/checkout", response_model=EnlaceOut)
def checkout(datos: AltaIn, session: SessionDep, user: VerifiedUser) -> EnlaceOut:
    """La URL de Checkout a la que mandar el navegador.

    Pide el correo verificado, como conectar Strava y por lo mismo: una suscripción atada
    a una dirección que nadie ha confirmado acaba en la cuenta equivocada, solo que aquí
    además hay dinero de por medio.
    """
    return EnlaceOut(url=facturacion_service.iniciar_alta(session, user, datos.plan))


@router.post("/premium/portal", response_model=EnlaceOut)
def portal(session: SessionDep, user: VerifiedUser) -> EnlaceOut:
    """La URL del portal de facturación: plan, tarjeta, facturas y baja."""
    return EnlaceOut(url=facturacion_service.abrir_portal(session, user))


@router.get("/premium/facturas", response_model=list[FacturaOut])
def facturas(session: SessionDep, user: VerifiedUser) -> list[FacturaOut]:
    """El historial de cobros. Lista vacía si no hay nada que enseñar, nunca un error.

    Es lo que convierte la pantalla en una gestión de verdad y no en un botón que manda a
    otro sitio: quien paga tiene derecho a ver qué se le ha cobrado sin salir de la app.
    """
    return [FacturaOut(**asdict(f)) for f in facturacion_service.facturas(session, user)]


@router.put("/premium/renovacion", response_model=SuscripcionOut)
def renovacion(datos: RenovacionIn, session: SessionDep, user: VerifiedUser) -> SuscripcionOut:
    """Apaga o enciende la renovación automática.

    La única acción de la gestión que no delega en el portal de Stripe: cancelar tiene que
    costar lo mismo que suscribirse. Cambiar de plan o de tarjeta sí va al portal, porque
    llevan prorrateos e impuestos detrás.
    """
    suscripcion = facturacion_service.cambiar_renovacion(session, user, datos.renovar)
    return SuscripcionOut.model_validate(suscripcion, from_attributes=True)


@router.post("/stripe/webhook", include_in_schema=False)
async def webhook(
    request: Request,
    session: SessionDep,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
) -> Response:
    """Lo que Stripe cuenta de un pago. La única fuente que mueve una suscripción.

    Fuera del esquema público: no es una ruta que nadie deba llamar a mano, y anunciarla en
    la documentación de la API solo invita a intentarlo.

    **El orden importa.** Primero se verifica la firma —sin eso, esto sería un endpoint
    donde cualquiera declara que ha pagado—, después se anota el identificador del aviso
    para no procesarlo dos veces, y solo entonces se aplica.

    Se responde 200 en todos los casos que no sean una firma inválida, incluidos los tipos
    que no interesan: un error devuelto a Stripe hace que reintente el mismo aviso durante
    tres días y que marque el endpoint como caído.
    """
    cuerpo = await request.body()

    try:
        aviso = facturacion_service.verificar(cuerpo, stripe_signature)
    except FirmaInvalidaError:
        # Sin detalle en la respuesta: quien esté probando firmas no necesita pistas.
        logger.warning("Aviso de pago con firma no válida")
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

    if facturacion_service.ya_procesado(session, aviso.id, aviso.tipo):
        return Response(status_code=status.HTTP_200_OK)

    facturacion_service.procesar(session, aviso)
    return Response(status_code=status.HTTP_200_OK)
