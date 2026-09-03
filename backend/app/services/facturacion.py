"""Lo que la pasarela dice, aplicado a la base de datos (Fase 5, tarea 2).

Dos direcciones, y conviene no confundirlas:

- **Hacia Stripe**: abrir Checkout para darse de alta y abrir el portal para todo lo demás.
  Son dos redirecciones y nada más; el pago ocurre fuera.
- **Desde Stripe**: el webhook. Es la **única** fuente que mueve el estado de una
  suscripción (ADR-031). La aplicación no marca a nadie como premium porque haya vuelto de
  Checkout con cara de contento: volver de Checkout significa que el navegador volvió, no
  que el cobro saliera bien, y confiar en la URL de retorno es regalar suscripciones a
  quien sepa escribirla a mano.

Ese es también el motivo de que la pantalla de retorno diga "estamos confirmando el pago"
en lugar de "ya eres premium": el webhook suele llegar en segundos, pero llega por su
cuenta, y prometer antes de tiempo obliga a desdecirse.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.billing import client as pasarela
from app.billing.client import Aviso, DatosSuscripcion, Factura, PasarelaError, Precio
from app.core.config import settings
from app.core.errors import ConflictError
from app.models.billing_event import BillingEvent
from app.models.enums import EstadoSuscripcion, PlanPremium
from app.models.subscription import Subscription
from app.models.user import User
from app.services import notifications as notifications_service
from app.services import premium as premium_service

logger = logging.getLogger(__name__)

# Los avisos que se atienden. El resto se acusa y se ignora: Stripe manda decenas de tipos
# y suscribirse a todos solo produce ruido en el log. Lo que no está aquí no cambia nada.
EVENTOS_ATENDIDOS = frozenset(
    {
        "checkout.session.completed",
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
        "invoice.payment_failed",
    }
)


def disponible() -> bool:
    return pasarela.disponible()


def precios() -> list[Precio]:
    return pasarela.precios()


# --- Hacia Stripe ---


def _url(camino: str) -> str:
    return f"{settings.FRONTEND_ORIGIN}{camino}"


def _cliente_de(session: Session, user: User) -> Subscription:
    """La fila de suscripción con un cliente de Stripe dentro, creándolo si hace falta.

    Se reutiliza siempre el mismo cliente. Crear uno nuevo en cada alta dejaría el
    historial de facturas repartido entre varias identidades y el portal solo enseñaría la
    última, que es exactamente cuando alguien necesita ver las anteriores.
    """
    suscripcion = premium_service.suscripcion_de(session, user)
    if suscripcion is not None and suscripcion.stripe_customer_id.startswith("cus_"):
        return suscripcion

    cliente_id = pasarela.crear_cliente(user.email, user.id, user.username)
    if suscripcion is None:
        suscripcion = Subscription(user_id=user.id, stripe_customer_id=cliente_id)
    else:
        # Había una fila de cortesía (`make premium`) sin cliente real detrás. Se
        # aprovecha en lugar de crear otra: el usuario solo puede tener una.
        suscripcion.stripe_customer_id = cliente_id
    session.add(suscripcion)
    session.commit()
    session.refresh(suscripcion)
    return suscripcion


def iniciar_alta(session: Session, user: User, plan: PlanPremium) -> str:
    """La URL de Checkout. Exige correo verificado en el router, no aquí."""
    if not disponible():
        raise ConflictError("Los pagos no están disponibles ahora mismo", code="pagos_no_activos")
    if premium_service.es_premium(session, user):
        # Un segundo Checkout con premium en curso acabaría en dos suscripciones y dos
        # cobros. Quien ya paga y quiere cambiar de plan va al portal, que sabe prorratear.
        raise ConflictError(
            "Ya tienes premium. Puedes cambiar de plan desde la gestión de tu suscripción.",
            code="ya_premium",
        )

    suscripcion = _cliente_de(session, user)
    try:
        url = pasarela.crear_checkout(
            suscripcion.stripe_customer_id,
            plan,
            user.id,
            exito_url=_url("/premium?pago=ok"),
            cancelar_url=_url("/premium?pago=cancelado"),
        )
    except PasarelaError as exc:
        logger.warning("No se pudo abrir Checkout", extra={"user_id": user.id}, exc_info=True)
        raise ConflictError(
            "No hemos podido abrir la pasarela de pago. Inténtalo en un rato.",
            code="pasarela_no_responde",
        ) from exc

    capture(Event.PREMIUM_CHECKOUT, str(user.id), {"plan": str(plan)})
    return url


def abrir_portal(session: Session, user: User) -> str:
    """La URL del portal: cambiar de plan, tarjeta, facturas y baja, todo alojado."""
    suscripcion = premium_service.suscripcion_de(session, user)
    if suscripcion is None or not suscripcion.stripe_customer_id.startswith("cus_"):
        # Incluye el caso de una suscripción de cortesía: no hay facturas que enseñar ni
        # nada que cancelar, y abrir un portal vacío confundiría más que no ofrecerlo.
        raise ConflictError("No tienes ninguna suscripción que gestionar", code="sin_suscripcion")
    try:
        return pasarela.crear_portal(suscripcion.stripe_customer_id, _url("/premium"))
    except PasarelaError as exc:
        raise ConflictError(
            "No hemos podido abrir la gestión de tu suscripción. Inténtalo en un rato.",
            code="pasarela_no_responde",
        ) from exc


def _con_cobro(session: Session, user: User) -> Subscription:
    """La suscripción de quien tiene una de verdad en Stripe, o un error explicado.

    Una fila de cortesía (`make premium`) no vale: no hay facturas que enseñar ni
    renovación que apagar, y dejar que el botón lo intente produciría un error de la
    pasarela en lugar de una explicación.
    """
    suscripcion = premium_service.suscripcion_de(session, user)
    if suscripcion is None or not suscripcion.stripe_customer_id.startswith("cus_"):
        raise ConflictError("No tienes ninguna suscripción que gestionar", code="sin_suscripcion")
    return suscripcion


def facturas(session: Session, user: User) -> list[Factura]:
    """El historial de cobros. Vacío si no hay suscripción o si Stripe no responde."""
    suscripcion = premium_service.suscripcion_de(session, user)
    if suscripcion is None or not suscripcion.stripe_customer_id.startswith("cus_"):
        return []
    return pasarela.facturas(suscripcion.stripe_customer_id)


def cambiar_renovacion(session: Session, user: User, renovar: bool) -> Subscription:
    """Apaga o vuelve a encender la renovación automática.

    Cancelar tiene que ser tan fácil como suscribirse, y por eso esto vive en la
    aplicación y no solo en el portal de Stripe. No se cobra ni se devuelve nada: lo
    pagado se conserva hasta el final del periodo.

    La respuesta de Stripe se aplica aquí mismo en lugar de esperar al webhook, que
    llegará igual y dirá lo mismo: quien acaba de pulsar "cancelar" tiene que ver el
    cambio en la pantalla que tiene delante, no dentro de unos segundos.
    """
    suscripcion = _con_cobro(session, user)
    if not suscripcion.stripe_subscription_id:
        raise ConflictError("No hay ninguna renovación en marcha", code="sin_suscripcion")

    try:
        datos = pasarela.cambiar_renovacion(suscripcion.stripe_subscription_id, renovar)
    except PasarelaError as exc:
        raise ConflictError(
            "No hemos podido cambiar tu renovación. Inténtalo en un rato.",
            code="pasarela_no_responde",
        ) from exc

    _sincronizar(session, datos)
    session.refresh(suscripcion)
    capture(
        Event.PREMIUM_BAJA_PROGRAMADA if not renovar else Event.PREMIUM_REANUDADA,
        str(user.id),
        {"plan": str(suscripcion.plan)},
    )
    return suscripcion


# --- Desde Stripe ---


def verificar(cuerpo: bytes, firma: str | None) -> Aviso:
    """Comprueba la firma del aviso y lo devuelve traducido."""
    return pasarela.verificar_webhook(cuerpo, firma)


def ya_procesado(session: Session, evento_id: str, tipo: str) -> bool:
    """Anota el aviso y dice si ya se había visto. Se apoya en la restricción única.

    Se consulta con un `INSERT` y no con un `SELECT` previo: dos reintentos simultáneos
    pasarían los dos por un `SELECT` que no encuentra nada, y solo el índice los separa.
    """
    try:
        session.add(BillingEvent(evento_id=evento_id, tipo=tipo))
        session.commit()
    except IntegrityError:
        session.rollback()
        logger.info("Aviso repetido, ignorado", extra={"evento": evento_id, "tipo": tipo})
        return True
    return False


def procesar(session: Session, aviso: Aviso) -> None:
    """Aplica un aviso ya verificado. No lanza por un tipo desconocido.

    Devolver un error a Stripe por un aviso que no nos interesa haría que lo reintentara
    durante tres días y que su panel marcara el endpoint como roto.
    """
    if aviso.tipo not in EVENTOS_ATENDIDOS:
        return

    if aviso.tipo == "checkout.session.completed":
        _alta_completada(session, aviso.objeto)
    elif aviso.tipo.startswith("customer.subscription."):
        _sincronizar(session, pasarela.normalizar(aviso.objeto))
    elif aviso.tipo == "invoice.payment_failed":
        _cobro_fallido(session, aviso.objeto)


def _usuario_de_cliente(session: Session, cliente_id: str) -> tuple[User, Subscription] | None:
    fila = session.exec(
        select(Subscription).where(Subscription.stripe_customer_id == cliente_id)
    ).first()
    if fila is None:
        logger.warning("Aviso de un cliente desconocido", extra={"cliente": cliente_id})
        return None
    user = session.get(User, fila.user_id)
    if user is None:  # pragma: no cover — la clave ajena es CASCADE
        return None
    return user, fila


def _alta_completada(session: Session, sesion: dict[str, Any]) -> None:
    """Alguien terminó de pagar en Checkout.

    Se vuelve a pedir la suscripción a Stripe en lugar de creer lo que trae la sesión: el
    objeto de Checkout no lleva el final del periodo, y ese es justo el dato del que
    depende todo lo demás.
    """
    suscripcion_id = sesion.get("subscription")
    if not suscripcion_id:  # pragma: no cover — solo en modo pago único
        return
    try:
        datos = pasarela.leer_suscripcion(suscripcion_id)
    except PasarelaError:
        logger.warning("No se pudo leer la suscripción recién creada", exc_info=True)
        return
    _sincronizar(session, datos, recien_creada=True)


def _sincronizar(session: Session, datos: DatosSuscripcion, recien_creada: bool = False) -> None:
    """Escribe en la fila lo que dice Stripe. Es el único camino que la mueve."""
    encontrado = _usuario_de_cliente(session, datos.cliente_id)
    if encontrado is None:
        return
    user, fila = encontrado

    era_premium = premium_service.activa(fila)

    fila.stripe_subscription_id = datos.id
    fila.estado = datos.estado
    fila.plan = datos.plan
    fila.periodo_fin = datos.periodo_fin
    fila.cancelar_al_final = datos.cancelar_al_final
    session.add(fila)
    session.commit()
    session.refresh(fila)

    es_premium = premium_service.activa(fila)

    if es_premium and not era_premium:
        notifications_service.premium_activado(session, user, fila.periodo_fin)
        capture(Event.PREMIUM_ALTA, str(user.id), {"plan": str(datos.plan), "nueva": recien_creada})
    elif era_premium and not es_premium:
        notifications_service.premium_terminado(session, user)
        capture(Event.PREMIUM_BAJA, str(user.id), {"plan": str(datos.plan)})

    logger.info(
        "Suscripción sincronizada",
        extra={"user_id": user.id, "estado": str(datos.estado), "premium": es_premium},
    )


def _cobro_fallido(session: Session, factura: dict[str, Any]) -> None:
    """La renovación no se ha podido cobrar.

    No se toca el estado: eso lo dirá `customer.subscription.updated` cuando Stripe decida
    que la suscripción pasa a `past_due`. Aquí solo se avisa a la persona, que es lo único
    que puede arreglarlo, y se hace pronto: cuanto antes cambie la tarjeta, menos
    probable es que la suscripción llegue a caerse.
    """
    encontrado = _usuario_de_cliente(session, factura.get("customer") or "")
    if encontrado is None:
        return
    user, fila = encontrado
    notifications_service.pago_fallido(session, user, fila.periodo_fin)
    capture(Event.PREMIUM_PAGO_FALLIDO, str(user.id), {})


def estado_desde_stripe(estado: str) -> EstadoSuscripcion:
    """Traducción de estados, expuesta para los tests y para el panel de administración."""
    return pasarela.ESTADOS.get(estado, EstadoSuscripcion.CANCELADA)
