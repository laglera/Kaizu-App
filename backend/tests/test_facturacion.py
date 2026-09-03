"""La pasarela de pago: abrirla y creer solo lo que viene firmado (Fase 5, tarea 2).

Ningún test habla con Stripe. Lo que se prueba es la frontera: qué se le manda, qué se
hace con lo que contesta y —sobre todo— qué pasa cuando llega un aviso que no ha mandado
él. Esa última parte es la que sostiene todo lo demás: sin verificación de firma, esta
ruta sería un endpoint público donde cualquiera declara haber pagado.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta

import pytest

from app.billing import client as pasarela
from app.core.config import settings
from app.models.billing_event import BillingEvent
from app.models.enums import EstadoSuscripcion, NotificationType, PlanPremium
from app.models.notification import Notification
from app.services import facturacion as facturacion_service
from app.services import premium as premium_service
from tests.factories import hacer_premium

SECRETO_WEBHOOK = "whsec_secreto_de_prueba"
PRECIO_MENSUAL = "price_mensual"
PRECIO_ANUAL = "price_anual"


@pytest.fixture(name="stripe_configurado")
def stripe_configurado_fixture(monkeypatch):
    """Deja la pasarela "encendida" sin que exista ninguna cuenta de Stripe detrás."""
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_de_prueba")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", SECRETO_WEBHOOK)
    monkeypatch.setattr(settings, "STRIPE_PRICE_MENSUAL", PRECIO_MENSUAL)
    monkeypatch.setattr(settings, "STRIPE_PRICE_ANUAL", PRECIO_ANUAL)
    pasarela.olvidar_precios()
    yield
    pasarela.olvidar_precios()


def suscripcion_stripe(
    *,
    id_="sub_1",
    cliente="cus_1",
    estado="active",
    price=PRECIO_MENSUAL,
    dias=30,
    cancelar=False,
) -> dict:
    """Una suscripción con la forma que tiene hoy la API de Stripe.

    El final del periodo va dentro de la línea y no en la raíz: en las versiones recientes
    se movió de sitio, y este diccionario existe para que ese detalle esté probado y no
    dependa de que alguien lo recuerde.
    """
    fin = int((datetime.now(UTC) + timedelta(days=dias)).timestamp())
    return {
        "id": id_,
        "customer": cliente,
        "status": estado,
        "cancel_at_period_end": cancelar,
        "items": {"data": [{"id": "si_1", "current_period_end": fin, "price": {"id": price}}]},
    }


def firmar(cuerpo: bytes, secreto: str = SECRETO_WEBHOOK) -> str:
    """La cabecera `Stripe-Signature` tal como la construye Stripe."""
    marca = int(time.time())
    firma = hmac.new(secreto.encode(), f"{marca}.".encode() + cuerpo, hashlib.sha256).hexdigest()
    return f"t={marca},v1={firma}"


def aviso(tipo: str, objeto: dict, evento_id: str = "evt_1") -> bytes:
    return json.dumps({"id": evento_id, "type": tipo, "data": {"object": objeto}}).encode()


def enviar(client, tipo: str, objeto: dict, evento_id: str = "evt_1", secreto=SECRETO_WEBHOOK):
    cuerpo = aviso(tipo, objeto, evento_id)
    return client.post(
        "/api/v1/stripe/webhook",
        content=cuerpo,
        headers={"Stripe-Signature": firmar(cuerpo, secreto), "Content-Type": "application/json"},
    )


# --- Sin configurar ---


class TestInerte:
    def test_sin_claves_la_pasarela_no_esta_disponible(self):
        assert facturacion_service.disponible() is False

    def test_la_pantalla_lo_dice_en_vez_de_ofrecer_un_boton_muerto(self, auth_client):
        datos = auth_client.get("/api/v1/premium").json()
        assert datos["disponible"] is False
        assert datos["precios"] == []

    def test_el_checkout_responde_que_no_hay_pagos(self, auth_client):
        respuesta = auth_client.post("/api/v1/premium/checkout", json={"plan": "mensual"})
        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "pagos_no_activos"

    def test_sin_secreto_el_webhook_rechaza_todo(self, client):
        cuerpo = aviso("customer.subscription.updated", suscripcion_stripe())
        respuesta = client.post(
            "/api/v1/stripe/webhook",
            content=cuerpo,
            headers={"Stripe-Signature": firmar(cuerpo)},
        )
        assert respuesta.status_code == 400


# --- Hacia Stripe ---


class TestAlta:
    def test_abre_checkout_y_guarda_el_cliente(
        self, auth_client, session, user, monkeypatch, stripe_configurado
    ):
        monkeypatch.setattr(pasarela, "crear_cliente", lambda *a, **k: "cus_nuevo")
        monkeypatch.setattr(pasarela, "crear_checkout", lambda *a, **k: "https://checkout/1")

        respuesta = auth_client.post("/api/v1/premium/checkout", json={"plan": "anual"})

        assert respuesta.status_code == 200
        assert respuesta.json()["url"] == "https://checkout/1"
        # La fila queda creada con el cliente aunque todavía no haya pago: es lo que
        # permite reutilizar el mismo cliente si abandona y vuelve mañana.
        suscripcion = premium_service.suscripcion_de(session, user)
        assert suscripcion.stripe_customer_id == "cus_nuevo"
        assert premium_service.es_premium(session, user) is False

    def test_el_segundo_intento_reutiliza_el_cliente(
        self, auth_client, session, user, monkeypatch, stripe_configurado
    ):
        creados = []
        monkeypatch.setattr(
            pasarela, "crear_cliente", lambda *a, **k: creados.append(1) or "cus_nuevo"
        )
        monkeypatch.setattr(pasarela, "crear_checkout", lambda *a, **k: "https://checkout/1")

        auth_client.post("/api/v1/premium/checkout", json={"plan": "mensual"})
        auth_client.post("/api/v1/premium/checkout", json={"plan": "mensual"})

        assert len(creados) == 1

    def test_quien_ya_paga_no_abre_un_segundo_checkout(
        self, auth_client, session, user, stripe_configurado
    ):
        """Dos suscripciones a la vez serían dos cobros. Para cambiar de plan, el portal."""
        hacer_premium(session, user)
        respuesta = auth_client.post("/api/v1/premium/checkout", json={"plan": "anual"})
        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "ya_premium"

    def test_si_stripe_no_responde_se_dice_sin_reventar(
        self, auth_client, monkeypatch, stripe_configurado
    ):
        monkeypatch.setattr(pasarela, "crear_cliente", lambda *a, **k: "cus_nuevo")

        def caido(*_a, **_k):
            raise pasarela.PasarelaError("timeout")

        monkeypatch.setattr(pasarela, "crear_checkout", caido)

        respuesta = auth_client.post("/api/v1/premium/checkout", json={"plan": "mensual"})
        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "pasarela_no_responde"


class TestPortal:
    def test_sin_suscripcion_no_hay_portal(self, auth_client, stripe_configurado):
        respuesta = auth_client.post("/api/v1/premium/portal")
        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "sin_suscripcion"

    def test_una_suscripcion_de_cortesia_tampoco_abre_portal(
        self, auth_client, session, user, stripe_configurado
    ):
        """`make premium` no crea nada en Stripe: no hay facturas que enseñar."""
        suscripcion = hacer_premium(session, user)
        suscripcion.stripe_customer_id = "cortesia:1"
        session.add(suscripcion)
        session.commit()

        assert auth_client.post("/api/v1/premium/portal").status_code == 409

    def test_con_cliente_devuelve_la_url(
        self, auth_client, session, user, monkeypatch, stripe_configurado
    ):
        hacer_premium(session, user)
        monkeypatch.setattr(pasarela, "crear_portal", lambda *a, **k: "https://portal/1")

        respuesta = auth_client.post("/api/v1/premium/portal")

        assert respuesta.status_code == 200
        assert respuesta.json()["url"] == "https://portal/1"


# --- Traducción de lo que dice Stripe ---


class TestNormalizar:
    def test_el_final_del_periodo_sale_de_la_linea(self, stripe_configurado):
        datos = pasarela.normalizar(suscripcion_stripe(dias=10))
        assert datos.periodo_fin > datetime.now(UTC) + timedelta(days=9)

    def test_el_plan_se_deduce_del_precio(self, stripe_configurado):
        assert pasarela.normalizar(suscripcion_stripe()).plan is PlanPremium.MENSUAL
        assert pasarela.normalizar(suscripcion_stripe(price=PRECIO_ANUAL)).plan is PlanPremium.ANUAL

    def test_un_precio_desconocido_deja_el_plan_sin_saber(self, stripe_configurado):
        assert pasarela.normalizar(suscripcion_stripe(price="price_viejo")).plan is None

    def test_trialing_cuenta_como_activa(self, stripe_configurado):
        assert pasarela.normalizar(suscripcion_stripe(estado="trialing")).estado is (
            EstadoSuscripcion.ACTIVA
        )

    def test_un_estado_desconocido_se_trata_como_cancelado(self, stripe_configurado):
        """El lado seguro del error: premium apagado se ve y se arregla; encendido para
        siempre no lo nota nadie."""
        assert pasarela.normalizar(suscripcion_stripe(estado="lo_que_sea")).estado is (
            EstadoSuscripcion.CANCELADA
        )


# --- Desde Stripe: el webhook ---


class TestWebhook:
    @pytest.fixture(autouse=True)
    def _configurado(self, stripe_configurado):
        return None

    @pytest.fixture(name="con_cliente")
    def con_cliente_fixture(self, session, user):
        """Una fila de suscripción ya creada, como la deja el primer Checkout."""
        from app.models.subscription import Subscription

        fila = Subscription(user_id=user.id, stripe_customer_id="cus_1")
        session.add(fila)
        session.commit()
        session.refresh(fila)
        return fila

    def test_una_firma_invalida_se_rechaza_y_no_toca_nada(self, client, session, con_cliente):
        cuerpo = aviso("customer.subscription.updated", suscripcion_stripe())
        respuesta = client.post(
            "/api/v1/stripe/webhook",
            content=cuerpo,
            headers={"Stripe-Signature": firmar(cuerpo, "whsec_otro_secreto")},
        )

        assert respuesta.status_code == 400
        assert session.get(type(con_cliente), con_cliente.id).periodo_fin is None
        assert session.query(BillingEvent).count() == 0

    def test_sin_cabecera_de_firma_tambien(self, client):
        respuesta = client.post("/api/v1/stripe/webhook", content=b"{}")
        assert respuesta.status_code == 400

    def test_el_alta_enciende_premium(self, client, session, user, con_cliente, monkeypatch):
        monkeypatch.setattr(
            pasarela, "leer_suscripcion", lambda _id: pasarela.normalizar(suscripcion_stripe())
        )

        respuesta = enviar(client, "checkout.session.completed", {"subscription": "sub_1"})

        assert respuesta.status_code == 200
        assert premium_service.es_premium(session, user) is True
        session.refresh(con_cliente)
        assert con_cliente.stripe_subscription_id == "sub_1"
        assert con_cliente.plan is PlanPremium.MENSUAL

    def test_el_alta_avisa_a_la_persona(self, client, session, user, con_cliente, monkeypatch):
        monkeypatch.setattr(
            pasarela, "leer_suscripcion", lambda _id: pasarela.normalizar(suscripcion_stripe())
        )
        enviar(client, "checkout.session.completed", {"subscription": "sub_1"})

        avisos = (
            session.query(Notification)
            .filter(Notification.tipo == NotificationType.PREMIUM_ACTIVADO)
            .all()
        )
        assert len(avisos) == 1

    def test_el_mismo_aviso_dos_veces_solo_cuenta_una(
        self, client, session, con_cliente, monkeypatch
    ):
        """Stripe reintenta durante tres días si no le contestan a la primera."""
        lecturas = []
        monkeypatch.setattr(
            pasarela,
            "leer_suscripcion",
            lambda _id: lecturas.append(1) or pasarela.normalizar(suscripcion_stripe()),
        )

        enviar(client, "checkout.session.completed", {"subscription": "sub_1"})
        enviar(client, "checkout.session.completed", {"subscription": "sub_1"})

        assert len(lecturas) == 1
        assert session.query(BillingEvent).count() == 1

    def test_la_cancelacion_programada_conserva_el_acceso(self, client, session, user, con_cliente):
        enviar(
            client,
            "customer.subscription.updated",
            suscripcion_stripe(cancelar=True),
        )

        session.refresh(con_cliente)
        assert con_cliente.cancelar_al_final is True
        assert premium_service.es_premium(session, user) is True

    def test_la_baja_definitiva_apaga_premium_y_avisa(self, client, session, user, con_cliente):
        enviar(client, "customer.subscription.updated", suscripcion_stripe(), "evt_alta")
        assert premium_service.es_premium(session, user) is True

        enviar(
            client,
            "customer.subscription.deleted",
            suscripcion_stripe(estado="canceled"),
            "evt_baja",
        )

        session.refresh(con_cliente)
        assert con_cliente.estado is EstadoSuscripcion.CANCELADA
        assert premium_service.es_premium(session, user) is False
        assert (
            session.query(Notification)
            .filter(Notification.tipo == NotificationType.PREMIUM_TERMINADO)
            .count()
            == 1
        )

    def test_un_cobro_fallido_avisa_pero_no_apaga_nada(self, client, session, user, con_cliente):
        enviar(client, "customer.subscription.updated", suscripcion_stripe(), "evt_alta")

        enviar(client, "invoice.payment_failed", {"customer": "cus_1"}, "evt_fallo")

        session.refresh(con_cliente)
        assert con_cliente.estado is EstadoSuscripcion.ACTIVA
        assert premium_service.es_premium(session, user) is True
        assert (
            session.query(Notification)
            .filter(Notification.tipo == NotificationType.PAGO_FALLIDO)
            .count()
            == 1
        )

    def test_el_impago_conserva_el_acceso_hasta_el_final(self, client, session, user, con_cliente):
        enviar(client, "customer.subscription.updated", suscripcion_stripe(estado="past_due"))

        session.refresh(con_cliente)
        assert con_cliente.estado is EstadoSuscripcion.IMPAGADA
        assert premium_service.es_premium(session, user) is True

    def test_un_tipo_que_no_interesa_se_acusa_y_se_ignora(self, client, session, con_cliente):
        """Devolver un error por un aviso que no importa haría que Stripe lo reintentara
        tres días y marcara el endpoint como caído."""
        respuesta = enviar(client, "charge.succeeded", {"id": "ch_1"})

        assert respuesta.status_code == 200
        session.refresh(con_cliente)
        assert con_cliente.periodo_fin is None

    def test_un_cliente_desconocido_no_revienta(self, client, session):
        respuesta = enviar(client, "customer.subscription.updated", suscripcion_stripe())

        assert respuesta.status_code == 200
        assert session.query(BillingEvent).count() == 1


# --- El panel de gestión (tarea 3) ---


class TestGestion:
    @pytest.fixture(autouse=True)
    def _configurado(self, stripe_configurado):
        return None

    def test_sin_suscripcion_el_historial_esta_vacio(self, auth_client):
        respuesta = auth_client.get("/api/v1/premium/facturas")
        assert respuesta.status_code == 200
        assert respuesta.json() == []

    def test_una_suscripcion_de_cortesia_no_tiene_facturas(self, auth_client, session, user):
        suscripcion = hacer_premium(session, user)
        suscripcion.stripe_customer_id = "cortesia:1"
        session.add(suscripcion)
        session.commit()

        assert auth_client.get("/api/v1/premium/facturas").json() == []

    def test_el_historial_llega_formateado(self, auth_client, session, user, monkeypatch):
        hacer_premium(session, user)
        monkeypatch.setattr(
            pasarela,
            "facturas",
            lambda *_a, **_k: [
                pasarela.Factura(
                    id="in_1",
                    fecha=datetime.now(UTC),
                    importe_centimos=300,
                    moneda="EUR",
                    pagada=True,
                    url="https://stripe/factura/1",
                )
            ],
        )

        datos = auth_client.get("/api/v1/premium/facturas").json()

        assert len(datos) == 1
        assert datos[0]["importe_centimos"] == 300
        assert datos[0]["url"] == "https://stripe/factura/1"

    def test_si_stripe_no_responde_el_historial_no_rompe_la_pantalla(
        self, auth_client, session, user, monkeypatch
    ):
        hacer_premium(session, user)

        def caido(*_a, **_k):
            raise RuntimeError("timeout")

        monkeypatch.setattr(pasarela, "_cliente", caido)

        assert auth_client.get("/api/v1/premium/facturas").json() == []

    def test_cancelar_conserva_el_acceso_hasta_el_final(
        self, auth_client, session, user, monkeypatch
    ):
        """Cancelar no es un botón de autodestrucción: lo pagado se conserva."""
        suscripcion = hacer_premium(session, user)
        suscripcion.stripe_customer_id = "cus_1"
        session.add(suscripcion)
        session.commit()
        monkeypatch.setattr(
            pasarela,
            "cambiar_renovacion",
            lambda _id, _renovar: pasarela.normalizar(suscripcion_stripe(cancelar=True)),
        )

        respuesta = auth_client.put("/api/v1/premium/renovacion", json={"renovar": False})

        assert respuesta.status_code == 200
        assert respuesta.json()["cancelar_al_final"] is True
        assert premium_service.es_premium(session, user) is True

    def test_reanudar_vuelve_a_encender_la_renovacion(
        self, auth_client, session, user, monkeypatch
    ):
        suscripcion = hacer_premium(session, user, cancelar_al_final=True)
        suscripcion.stripe_customer_id = "cus_1"
        session.add(suscripcion)
        session.commit()
        monkeypatch.setattr(
            pasarela,
            "cambiar_renovacion",
            lambda _id, _renovar: pasarela.normalizar(suscripcion_stripe(cancelar=False)),
        )

        respuesta = auth_client.put("/api/v1/premium/renovacion", json={"renovar": True})

        assert respuesta.json()["cancelar_al_final"] is False

    def test_sin_suscripcion_no_hay_renovacion_que_cambiar(self, auth_client):
        respuesta = auth_client.put("/api/v1/premium/renovacion", json={"renovar": False})
        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "sin_suscripcion"

    def test_la_cancelacion_no_dispara_el_aviso_de_premium_terminado(
        self, auth_client, session, user, monkeypatch
    ):
        """Quien cancela sigue siendo premium: avisarle de que se ha acabado sería falso,
        y es justo el aviso que hace que alguien crea que ha perdido lo que pagó."""
        suscripcion = hacer_premium(session, user)
        suscripcion.stripe_customer_id = "cus_1"
        session.add(suscripcion)
        session.commit()
        monkeypatch.setattr(
            pasarela,
            "cambiar_renovacion",
            lambda _id, _renovar: pasarela.normalizar(suscripcion_stripe(cancelar=True)),
        )

        auth_client.put("/api/v1/premium/renovacion", json={"renovar": False})

        assert (
            session.query(Notification)
            .filter(Notification.tipo == NotificationType.PREMIUM_TERMINADO)
            .count()
            == 0
        )
