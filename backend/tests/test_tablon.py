"""Tablón del clan (PROJECT.md §7, Fase 3, tarea 8).

La tarea venía marcada como opcional y se resolvió como tablón y no como mensajería. Los
tests defienden esa frontera además del comportamiento: quien no está dentro no lee nada,
el texto retirado no sale del servidor, y hay un freno para que seis personas no puedan
dejar el tablón ilegible en dos minutos.
"""

import pytest

from app.core import game
from app.core.errors import (
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
)
from app.services import clanes as clanes_service
from app.services import tablon as tablon_service
from tests.factories import crear_clan, crear_usuario, meter_en_clan


@pytest.fixture(name="clan")
def clan_fixture(session, user):
    return crear_clan(session, user)


@pytest.fixture(name="companero")
def companero_fixture(session, clan):
    otro = crear_usuario(session)
    meter_en_clan(session, clan, otro)
    return otro


class TestEscribir:
    def test_un_mensaje_aparece_en_el_tablon(self, session, user, clan, companero):
        tablon_service.escribir(session, user, "Hoy no puedo, me he lesionado")

        _, mensajes = tablon_service.leer(session, companero)
        assert [m.texto for m in mensajes] == ["Hoy no puedo, me he lesionado"]

    def test_los_mensajes_salen_del_mas_antiguo_al_mas_nuevo(self, session, user, clan):
        for texto in ("primero", "segundo", "tercero"):
            tablon_service.escribir(session, user, texto)

        _, mensajes = tablon_service.leer(session, user)
        assert [m.texto for m in mensajes] == ["primero", "segundo", "tercero"]

    def test_un_mensaje_vacio_no_pasa(self, session, user, clan):
        with pytest.raises(BadRequestError) as error:
            tablon_service.escribir(session, user, "   ")
        assert error.value.code == "mensaje_vacio"

    def test_hay_un_limite_de_longitud(self, session, user, clan):
        """Es un tablón para avisar de algo, no una mensajería: el límite marca la
        diferencia mejor que cualquier explicación en la interfaz."""
        with pytest.raises(BadRequestError) as error:
            tablon_service.escribir(session, user, "x" * (game.CLAN_MESSAGE_MAX_CHARS + 1))
        assert error.value.code == "mensaje_largo"

    def test_hay_freno_contra_la_inundacion(self, session, user, clan):
        for i in range(game.CLAN_MESSAGES_PER_HOUR):
            tablon_service.escribir(session, user, f"mensaje {i}")

        with pytest.raises(TooManyRequestsError) as error:
            tablon_service.escribir(session, user, "uno más")
        assert error.value.code == "demasiados_mensajes"

    def test_sin_clan_no_hay_tablon(self, session):
        huerfano = crear_usuario(session)
        with pytest.raises(NotFoundError) as error:
            tablon_service.escribir(session, huerfano, "hola")
        assert error.value.code == "sin_clan"


class TestVisibilidad:
    def test_alguien_de_fuera_no_lee_el_tablon(self, session, user, clan):
        tablon_service.escribir(session, user, "algo privado del clan")
        extrano = crear_usuario(session)

        with pytest.raises(NotFoundError):
            tablon_service.leer(session, extrano)

    def test_quien_sale_deja_de_leerlo(self, session, user, clan, companero):
        """Incluidos los mensajes que escribió: el tablón es del clan, no de sus autores."""
        tablon_service.escribir(session, companero, "estuve aquí")
        clanes_service.salir(session, companero)

        with pytest.raises(NotFoundError):
            tablon_service.leer(session, companero)

    def test_dos_clanes_no_comparten_tablon(self, session, user, clan):
        tablon_service.escribir(session, user, "mensaje del primero")
        otra = crear_usuario(session)
        crear_clan(session, otra, nombre="El otro clan")

        _, mensajes = tablon_service.leer(session, otra)
        assert mensajes == []


class TestRetirar:
    def test_el_autor_retira_lo_suyo(self, session, user, clan, companero):
        mensaje = tablon_service.escribir(session, companero, "me he equivocado")
        tablon_service.retirar(session, companero, mensaje.id)

        _, mensajes = tablon_service.leer(session, user)
        assert mensajes[0].visible is False

    def test_el_lider_tambien_puede(self, session, user, clan, companero):
        """Es la única moderación que hay aquí dentro: sin ella, la única respuesta a un
        mensaje fuera de lugar sería expulsar a quien lo escribió."""
        mensaje = tablon_service.escribir(session, companero, "algo fuera de lugar")
        tablon_service.retirar(session, user, mensaje.id)

        _, mensajes = tablon_service.leer(session, user)
        assert mensajes[0].visible is False

    def test_un_miembro_cualquiera_no_retira_lo_ajeno(self, session, user, clan, companero):
        mensaje = tablon_service.escribir(session, user, "mensaje del líder")

        with pytest.raises(ForbiddenError) as error:
            tablon_service.retirar(session, companero, mensaje.id)
        assert error.value.code == "mensaje_ajeno"

    def test_el_hueco_se_conserva(self, session, user, clan):
        """Una conversación con agujeros silenciosos se lee peor que una con huecos
        explicados."""
        tablon_service.escribir(session, user, "primero")
        segundo = tablon_service.escribir(session, user, "segundo")
        tablon_service.escribir(session, user, "tercero")
        tablon_service.retirar(session, user, segundo.id)

        _, mensajes = tablon_service.leer(session, user)
        assert len(mensajes) == 3
        assert [m.visible for m in mensajes] == [True, False, True]

    def test_retirar_un_mensaje_de_otro_clan_es_un_404(self, session, user, clan):
        otra = crear_usuario(session)
        crear_clan(session, otra, nombre="Otro")
        suyo = tablon_service.escribir(session, otra, "su mensaje")

        with pytest.raises(NotFoundError):
            tablon_service.retirar(session, user, suyo.id)


class TestApi:
    def test_el_texto_retirado_no_sale_del_servidor(self, session, auth_client, user):
        """Mandarlo para que el cliente decida no pintarlo lo deja igualmente en las
        herramientas del navegador, y entonces retirarlo no habría servido de nada."""
        crear_clan(session, user)
        creado = auth_client.post("/api/v1/clanes/tablon", json={"texto": "algo comprometido"})
        assert creado.status_code == 201

        mensaje_id = creado.json()["id"]
        assert auth_client.delete(f"/api/v1/clanes/tablon/{mensaje_id}").status_code == 204

        mensajes = auth_client.get("/api/v1/clanes/tablon").json()["mensajes"]
        assert mensajes[0]["retirado"] is True
        assert mensajes[0]["texto"] == ""
        assert "comprometido" not in str(mensajes)

    def test_sin_clan_el_tablon_responde_404(self, auth_client):
        respuesta = auth_client.get("/api/v1/clanes/tablon")
        assert respuesta.status_code == 404
        assert respuesta.json()["code"] == "sin_clan"

    def test_hace_falta_sesion(self, client):
        assert client.get("/api/v1/clanes/tablon").status_code == 401
