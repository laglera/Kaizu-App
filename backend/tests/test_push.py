"""Notificaciones push (PROJECT.md §7, Fase 3, tarea 7).

El envío real no se prueba aquí: exige un navegador suscrito y un servicio de push de
verdad, y montar un doble de eso probaría el doble. Lo que sí se prueba es todo lo que
puede romperse sin salir del servidor —qué se empuja y qué no, qué pasa sin claves, y que
un fallo del push no arrastre al aviso in-app—, que es donde estarían los errores caros.
"""

from datetime import date

import pytest

from app.core.config import settings
from app.models.enums import NotificationType
from app.models.notification import Notification
from app.services import notifications
from app.services import push as push_service
from tests.factories import crear_usuario


@pytest.fixture(name="con_claves")
def con_claves_fixture(monkeypatch):
    """Push configurado, sin llegar a enviar nada."""
    monkeypatch.setattr(settings, "VAPID_PUBLIC_KEY", "clave-publica-de-prueba")
    monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "clave-privada-de-prueba")


class TestConfiguracion:
    def test_sin_claves_esta_inerte(self, monkeypatch):
        """Como Sentry sin DSN: la aplicación funciona igual y no se envía nada."""
        monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "")
        assert push_service.activo() is False

    def test_con_claves_esta_activo(self, con_claves):
        assert push_service.activo() is True

    def test_sin_claves_no_intenta_enviar(self, session, user, monkeypatch):
        monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "")
        push_service.suscribir(session, user, "https://push.example/abc", "clave", "auth")

        enviados = push_service.enviar(
            session, user, NotificationType.HABITO_PENDIENTE, "Título", "Cuerpo"
        )
        assert enviados == 0


class TestSuscripciones:
    def test_suscribir_dos_veces_el_mismo_navegador_no_duplica(self, session, user):
        push_service.suscribir(session, user, "https://push.example/abc", "k1", "a1")
        push_service.suscribir(session, user, "https://push.example/abc", "k2", "a2")

        suscripciones = push_service.suscripciones_de(session, user)
        assert len(suscripciones) == 1
        assert suscripciones[0].p256dh == "k2"

    def test_un_navegador_compartido_cambia_de_dueno(self, session, user):
        """El endpoint es el mismo si otra persona entra en el mismo navegador; dejarlo
        apuntando al anterior le mandaría a este los avisos de aquella."""
        otra = crear_usuario(session)
        push_service.suscribir(session, user, "https://push.example/abc", "k", "a")
        push_service.suscribir(session, otra, "https://push.example/abc", "k", "a")

        assert push_service.suscripciones_de(session, user) == []
        assert len(push_service.suscripciones_de(session, otra)) == 1

    def test_una_persona_puede_tener_varios_navegadores(self, session, user):
        push_service.suscribir(session, user, "https://push.example/movil", "k", "a")
        push_service.suscribir(session, user, "https://push.example/portatil", "k", "a")

        assert len(push_service.suscripciones_de(session, user)) == 2

    def test_desuscribir_solo_borra_la_propia(self, session, user):
        otra = crear_usuario(session)
        push_service.suscribir(session, user, "https://push.example/mia", "k", "a")
        push_service.suscribir(session, otra, "https://push.example/suya", "k", "a")

        push_service.desuscribir(session, user, "https://push.example/suya")
        assert len(push_service.suscripciones_de(session, otra)) == 1


class TestQueSeEmpuja:
    def test_solo_lo_que_caduca(self):
        """El criterio es "¿esto pierde valor si se lee dentro de tres horas?". Un clan de
        seis personas genera decenas de avisos al día y empujarlos todos es la forma más
        rápida de que alguien apague las notificaciones."""
        assert NotificationType.HABITO_PENDIENTE in push_service.EMPUJABLES
        assert NotificationType.JURADO_PENDIENTE in push_service.EMPUJABLES

        assert NotificationType.BUDDY_REACCION not in push_service.EMPUJABLES
        assert NotificationType.CLAN_MIEMBRO_NUEVO not in push_service.EMPUJABLES
        assert NotificationType.LOGRO_DESBLOQUEADO not in push_service.EMPUJABLES

    def test_lo_no_empujable_no_se_envia(self, session, user, con_claves):
        push_service.suscribir(session, user, "https://push.example/abc", "k", "a")
        enviados = push_service.enviar(
            session, user, NotificationType.BUDDY_REACCION, "Te han aplaudido", "Alguien te vio"
        )
        assert enviados == 0

    def test_cada_tipo_lleva_a_su_pantalla(self):
        """Un push que abre la portada obliga a buscar aquello de lo que avisaba."""
        assert push_service.url_de(NotificationType.JURADO_PENDIENTE) == "/jurado"
        assert push_service.url_de(NotificationType.TEMPORADA_CERRADA) == "/liga"
        assert push_service.url_de(NotificationType.CUENTA_BLOQUEADA) == "/bloqueado"

    def test_todo_lo_empujable_tiene_destino_propio(self):
        """Un tipo empujable sin destino caería en el dashboard por defecto y el aviso
        perdería la mitad de su utilidad."""
        for tipo in push_service.EMPUJABLES:
            assert push_service.url_de(tipo) != "/dashboard" or tipo in {
                NotificationType.HABITO_PENDIENTE,
                NotificationType.RACHA_ROTA,
            }


class TestAislamiento:
    def test_un_fallo_del_push_no_impide_el_aviso_in_app(
        self, session, user, con_claves, monkeypatch
    ):
        """El aviso in-app es el canal fiable; el push es un extra. Si se cae el extra, el
        aviso tiene que quedar guardado igual."""

        def explota(*_args, **_kwargs):
            raise RuntimeError("el servicio de push no responde")

        monkeypatch.setattr(push_service, "enviar", explota)
        notifications.habito_pendiente(session, user, date(2026, 9, 1), 2)

        guardados = session.query(Notification).filter(Notification.user_id == user.id).all()
        assert len(guardados) == 1


class TestApi:
    def test_la_clave_publica_no_pide_sesion(self, client):
        """Va incrustada en el bundle del navegador: exigir un token sería teatro."""
        respuesta = client.get("/api/v1/push/clave")
        assert respuesta.status_code == 200
        assert {"activo", "clave_publica"} == set(respuesta.json())

    def test_suscribirse_exige_sesion(self, client):
        respuesta = client.post(
            "/api/v1/push",
            json={"endpoint": "https://push.example/abc", "p256dh": "clave", "auth": "auth1"},
        )
        assert respuesta.status_code == 401

    def test_el_ciclo_completo_por_http(self, auth_client):
        assert auth_client.get("/api/v1/push").json()["suscripciones"] == 0

        alta = auth_client.post(
            "/api/v1/push",
            json={"endpoint": "https://push.example/abc", "p256dh": "clave-larga", "auth": "auth1"},
        )
        assert alta.status_code == 204
        assert auth_client.get("/api/v1/push").json()["suscripciones"] == 1

        baja = auth_client.request(
            "DELETE", "/api/v1/push", json={"endpoint": "https://push.example/abc"}
        )
        assert baja.status_code == 204
        assert auth_client.get("/api/v1/push").json()["suscripciones"] == 0
