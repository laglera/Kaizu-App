"""La pasarela de pago, aislada en un módulo (Fase 5, tarea 2).

Es la misma frontera que `storage/client.py` pone entre la app y S3: aquí dentro se
conoce a Stripe, y fuera solo se conocen cuatro estructuras propias. Si un día hubiera que
cambiar de proveedor, el trabajo estaría acotado a este fichero y a `services/facturacion`.

**Inerte sin credenciales.** Sin `STRIPE_SECRET_KEY` y sin los dos identificadores de
precio, `disponible()` devuelve `False`, la aplicación no ofrece suscribirse y todo lo
demás funciona igual —el mismo trato que Sentry sin DSN, el push sin VAPID o Strava sin
claves—.

**Kaizu no ve una tarjeta en su vida** (ADR-030). El pago ocurre en las páginas alojadas
de Stripe: Checkout para darse de alta y el portal de facturación para cambiar de plan,
actualizar la tarjeta, ver las facturas y cancelar. Ni un número de tarjeta, ni un IBAN, ni
una dirección de facturación pasan por este servidor, y por eso no hay nada que proteger
aquí que no proteja ya Stripe.

**La versión de la API va clavada.** Stripe mueve cosas de sitio entre versiones —en las
recientes, el final del periodo dejó de estar en la suscripción y pasó a sus líneas— y una
versión que cambia sola el día que se despliega es un fallo en producción sin ningún commit
detrás.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.models.enums import EstadoSuscripcion, PlanPremium

logger = logging.getLogger(__name__)

# La versión con la que se escribió este módulo. No se sube sin leer el registro de
# cambios de Stripe y volver a pasar los tests del webhook.
API_VERSION = "2026-08-26.dahlia"

# Diez segundos: esto corre dentro de una petición web y un proveedor lento no puede
# convertirse en una pantalla colgada. Es el mismo tope que usa la integración de Strava.
TIMEOUT = 10.0

# Cuánto se recuerda un precio antes de volver a preguntarlo. Los precios no cambian casi
# nunca y la pantalla de premium se abre mucho; una hora evita una llamada a Stripe por
# visita sin que un cambio de tarifa tarde un día en verse.
PRECIOS_TTL_SEGUNDOS = 3600

# Qué estado de Stripe es qué estado nuestro. `trialing` cuenta como activa —si algún día
# hay periodo de prueba, quien esté dentro tiene premium—; `incomplete` no, porque es un
# pago que aún no ha salido bien.
ESTADOS: dict[str, EstadoSuscripcion] = {
    "active": EstadoSuscripcion.ACTIVA,
    "trialing": EstadoSuscripcion.ACTIVA,
    "past_due": EstadoSuscripcion.IMPAGADA,
    "unpaid": EstadoSuscripcion.IMPAGADA,
    "canceled": EstadoSuscripcion.CANCELADA,
    "incomplete": EstadoSuscripcion.CANCELADA,
    "incomplete_expired": EstadoSuscripcion.CANCELADA,
    "paused": EstadoSuscripcion.CANCELADA,
}


class PasarelaError(RuntimeError):
    """Fallo hablando con Stripe. Lo traduce el servicio, no el router."""


class FirmaInvalidaError(PasarelaError):
    """El cuerpo del webhook no viene firmado por Stripe, o la firma no cuadra.

    Se distingue de un fallo cualquiera porque la respuesta es distinta: esto no se
    reintenta ni se registra como incidencia del proveedor, se rechaza.
    """


@dataclass(frozen=True, slots=True)
class Precio:
    plan: PlanPremium
    importe_centimos: int
    moneda: str


@dataclass(frozen=True, slots=True)
class Aviso:
    """Un evento del webhook, ya verificado y traducido a estructuras del lenguaje.

    `objeto` es un diccionario normal y no el objeto de Stripe: los suyos no responden a
    `.get()` —lanzan un `AttributeError` explicando que no son diccionarios— y dejar que
    circulen por los servicios metería esa peculiaridad en cada función que los toca.
    """

    id: str
    tipo: str
    objeto: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Factura:
    """Una factura, reducida a lo que se enseña.

    El PDF y la página con el detalle los aloja Stripe: son enlaces suyos, con su propia
    caducidad, y reimprimir facturas es exactamente el tipo de cosa que no conviene hacer
    a mano cuando hay impuestos de por medio.
    """

    id: str
    fecha: datetime
    importe_centimos: int
    moneda: str
    pagada: bool
    url: str | None


@dataclass(frozen=True, slots=True)
class DatosSuscripcion:
    """Una suscripción de Stripe, reducida a lo que Kaizu necesita."""

    id: str
    cliente_id: str
    estado: EstadoSuscripcion
    plan: PlanPremium | None
    periodo_fin: datetime | None
    cancelar_al_final: bool


def disponible() -> bool:
    return bool(
        settings.STRIPE_SECRET_KEY and settings.STRIPE_PRICE_MENSUAL and settings.STRIPE_PRICE_ANUAL
    )


def _cliente():  # noqa: ANN202 — el tipo vive dentro del import diferido
    """Import diferido, como el de `anthropic` en la plausibilidad: la dependencia solo
    hace falta cuando la pasarela está encendida, y así el backend arranca sin ella."""
    import stripe

    return stripe.StripeClient(
        settings.STRIPE_SECRET_KEY,
        stripe_version=API_VERSION,
        # Dos reintentos: Stripe los hace idempotentes por su cuenta en las lecturas, y en
        # las escrituras de aquí —crear un cliente, abrir una sesión alojada— repetir una
        # petición que se perdió por red no duplica ningún cobro.
        max_network_retries=2,
    )


def _price_id(plan: PlanPremium) -> str:
    return (
        settings.STRIPE_PRICE_MENSUAL
        if plan is PlanPremium.MENSUAL
        else settings.STRIPE_PRICE_ANUAL
    )


# --- Precios ---

_cache_precios: tuple[float, list[Precio]] | None = None


def precios() -> list[Precio]:
    """Lo que cuesta, preguntado a Stripe.

    El importe no se guarda en el código ni en el `.env` a propósito: dos sitios donde
    escribir un precio son dos sitios que pueden discrepar, y enseñar un precio distinto
    del que se cobra no es un fallo de interfaz, es un problema legal. Stripe es la única
    fuente y la respuesta se recuerda una hora.

    Si Stripe no contesta se devuelve la lista vacía en lugar de propagar: la pantalla
    enseña la oferta sin la cifra y el botón sigue llevando a Checkout, donde el precio
    aparece de todas formas. Romper la página entera por no poder pintar "3 €" sería peor.
    """
    global _cache_precios

    if not disponible():
        return []
    if _cache_precios and time.monotonic() - _cache_precios[0] < PRECIOS_TTL_SEGUNDOS:
        return _cache_precios[1]

    try:
        cliente = _cliente()
        encontrados = []
        for plan in PlanPremium:
            precio = cliente.v1.prices.retrieve(_price_id(plan), options={"timeout": TIMEOUT})
            if precio.unit_amount is None:
                continue
            encontrados.append(
                Precio(
                    plan=plan,
                    importe_centimos=precio.unit_amount,
                    moneda=precio.currency.upper(),
                )
            )
    except Exception:  # noqa: BLE001
        logger.warning("No se han podido leer los precios de Stripe", exc_info=True)
        return _cache_precios[1] if _cache_precios else []

    _cache_precios = (time.monotonic(), encontrados)
    return encontrados


def olvidar_precios() -> None:
    """Vacía la caché de precios. Existe para los tests y para el arranque del proceso."""
    global _cache_precios
    _cache_precios = None


# --- Clientes y sesiones alojadas ---


def crear_cliente(email: str, user_id: int, username: str) -> str:
    """Da de alta a la persona como cliente en Stripe y devuelve su identificador.

    Se crea aquí y no se deja que lo haga Checkout: con un cliente propio, quien vuelve al
    cabo de un año encuentra sus facturas antiguas en el portal en vez de estrenar una
    identidad nueva cada vez.
    """
    try:
        cliente = _cliente().v1.customers.create(
            params={
                "email": email,
                # El id de Kaizu viaja en los metadatos, no en el nombre: es lo que permite
                # reconstruir a quién pertenece un cobro cuando se mira desde Stripe.
                "metadata": {"user_id": str(user_id), "username": username},
            },
            options={"timeout": TIMEOUT},
        )
    except Exception as exc:  # noqa: BLE001
        raise PasarelaError(str(exc)) from exc
    return cliente.id


def crear_checkout(
    cliente_id: str, plan: PlanPremium, user_id: int, exito_url: str, cancelar_url: str
) -> str:
    """La URL de Checkout a la que mandar el navegador."""
    try:
        sesion = _cliente().v1.checkout.sessions.create(
            params={
                "mode": "subscription",
                "customer": cliente_id,
                "line_items": [{"price": _price_id(plan), "quantity": 1}],
                "success_url": exito_url,
                "cancel_url": cancelar_url,
                # `client_reference_id` es lo que ata la sesión a la cuenta cuando el
                # webhook llega. Sin él, un pago sería un cobro sin dueño conocido.
                "client_reference_id": str(user_id),
                "subscription_data": {"metadata": {"user_id": str(user_id)}},
                # Sin recogida de datos que no hacen falta: para una suscripción digital
                # de tres euros no se pide una dirección postal.
                "billing_address_collection": "auto",
            },
            options={"timeout": TIMEOUT},
        )
    except Exception as exc:  # noqa: BLE001
        raise PasarelaError(str(exc)) from exc
    if not sesion.url:
        raise PasarelaError("Stripe no ha devuelto una URL de pago")
    return sesion.url


def crear_portal(cliente_id: str, volver_url: str) -> str:
    """La URL del portal de facturación: cambiar de plan, tarjeta, facturas y baja.

    Todo eso lo aloja Stripe y no se reimplementa aquí. Un formulario propio de
    cancelación tendría que mantenerse al día con prorrateos, impuestos y reintentos, y
    equivocarse en eso cuesta dinero de otra gente.
    """
    try:
        sesion = _cliente().v1.billing_portal.sessions.create(
            params={"customer": cliente_id, "return_url": volver_url},
            options={"timeout": TIMEOUT},
        )
    except Exception as exc:  # noqa: BLE001
        raise PasarelaError(str(exc)) from exc
    return sesion.url


def facturas(cliente_id: str, limite: int = 12) -> list[Factura]:
    """Las últimas facturas de esa persona, de la más reciente a la más antigua.

    Doce por defecto: un año de plan mensual. Devuelve la lista vacía si Stripe no
    responde, en lugar de propagar: la pantalla de la suscripción tiene que seguir
    enseñando el estado y el botón de cancelar aunque el historial no se pueda pintar.
    """
    try:
        pagina = _cliente().v1.invoices.list(
            params={"customer": cliente_id, "limit": limite},
            options={"timeout": TIMEOUT},
        )
    except Exception:  # noqa: BLE001
        logger.warning("No se han podido leer las facturas", exc_info=True)
        return []

    return [
        Factura(
            id=f.id or "",
            fecha=datetime.fromtimestamp(f.created, tz=UTC),
            importe_centimos=f.amount_paid if f.amount_paid else (f.amount_due or 0),
            moneda=(f.currency or "eur").upper(),
            pagada=f.status == "paid",
            url=f.hosted_invoice_url,
        )
        for f in pagina.data
    ]


def cambiar_renovacion(suscripcion_id: str, renovar: bool) -> DatosSuscripcion:
    """Enciende o apaga la renovación automática.

    Es lo único de la gestión que se hace desde Kaizu y no desde el portal, y el motivo es
    que cancelar tiene que ser tan fácil como suscribirse. Todo lo demás —cambiar de plan,
    la tarjeta, los datos fiscales— lleva prorrateos e impuestos detrás y ahí sí conviene
    el formulario del proveedor.

    No cancela nada al instante: marca que no se renueve. Lo pagado se conserva hasta el
    final del periodo, que es lo que corresponde.
    """
    try:
        bruta = _cliente().v1.subscriptions.update(
            suscripcion_id,
            params={"cancel_at_period_end": not renovar},
            options={"timeout": TIMEOUT},
        )
    except Exception as exc:  # noqa: BLE001
        raise PasarelaError(str(exc)) from exc
    return normalizar(bruta)


# --- Lectura de suscripciones ---


def leer_suscripcion(suscripcion_id: str) -> DatosSuscripcion:
    try:
        bruta = _cliente().v1.subscriptions.retrieve(suscripcion_id, options={"timeout": TIMEOUT})
    except Exception as exc:  # noqa: BLE001
        raise PasarelaError(str(exc)) from exc
    return normalizar(bruta)


def normalizar(bruta: dict[str, Any]) -> DatosSuscripcion:
    """Traduce la suscripción de Stripe a la estructura propia.

    Es el único sitio del proyecto que sabe cómo está montado el objeto de Stripe, y por
    eso es donde se absorben sus cambios de forma: en las versiones recientes de la API,
    el final del periodo ya no está en la suscripción sino en cada una de sus líneas.
    """
    lineas = bruta["items"]["data"]
    primera = lineas[0] if lineas else None

    periodo_fin = None
    if primera is not None and primera.get("current_period_end"):
        periodo_fin = datetime.fromtimestamp(primera["current_period_end"], tz=UTC)

    plan = None
    if primera is not None:
        price_id = (primera.get("price") or {}).get("id")
        if price_id == settings.STRIPE_PRICE_MENSUAL:
            plan = PlanPremium.MENSUAL
        elif price_id == settings.STRIPE_PRICE_ANUAL:
            plan = PlanPremium.ANUAL

    cliente = bruta.get("customer")
    return DatosSuscripcion(
        id=bruta["id"],
        cliente_id=cliente if isinstance(cliente, str) else (cliente or {}).get("id", ""),
        # Un estado que no conocemos se trata como cancelado: es el lado seguro del error,
        # y "premium apagado por un estado raro" se ve y se arregla, mientras que "premium
        # encendido para siempre" no lo nota nadie.
        estado=ESTADOS.get(bruta.get("status", ""), EstadoSuscripcion.CANCELADA),
        plan=plan,
        periodo_fin=periodo_fin,
        cancelar_al_final=bool(bruta.get("cancel_at_period_end")),
    )


# --- Webhook ---


def verificar_webhook(cuerpo: bytes, firma: str | None) -> Aviso:
    """Comprueba que el aviso viene de Stripe y lo devuelve ya interpretado.

    Es la comprobación que sostiene todo lo demás: sin ella, esta ruta sería un endpoint
    público donde cualquiera puede mandar un JSON que diga "esta persona ha pagado". La
    firma la valida el SDK del proveedor a propósito, y no una implementación propia de
    HMAC: es el único trozo del sistema donde un error sutil se traduce en suscripciones
    regaladas, y ahí no se ahorra una dependencia.
    """
    import stripe

    if not settings.STRIPE_WEBHOOK_SECRET:
        raise FirmaInvalidaError("El webhook no está configurado en este servidor")
    if not firma:
        raise FirmaInvalidaError("Falta la cabecera de firma")

    try:
        evento = _cliente().construct_event(cuerpo, firma, settings.STRIPE_WEBHOOK_SECRET)
    except stripe.SignatureVerificationError as exc:
        raise FirmaInvalidaError(str(exc)) from exc
    except ValueError as exc:
        raise FirmaInvalidaError("El cuerpo del aviso no es JSON válido") from exc

    return Aviso(
        id=evento["id"],
        tipo=evento["type"],
        objeto=evento["data"]["object"].to_dict(),
    )
