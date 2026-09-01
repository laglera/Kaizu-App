"""Boleta compartible (PROJECT.md §7, Fase 3, tarea 6).

Es la única superficie de Kaizu que responde sin sesión, así que estos tests son sobre
todo tests de privacidad: qué sale en la tarjeta, qué no puede salir nunca, y que retirar
el enlace lo apaga de verdad.
"""

import pytest

from app.core.errors import NotFoundError
from app.services import compartir as compartir_service
from tests.factories import crear_habito, crear_log, crear_usuario


class TestCompartir:
    def test_el_slug_es_opaco_y_no_correlativo(self, session, user):
        """Con `/b/1`, `/b/2`, `/b/3` cualquiera recorrería las boletas de todo el mundo.
        Se compara con el de otra persona en vez de buscar el id dentro: en un token
        aleatorio de 43 caracteres, un id de un dígito aparece por puro azar."""
        mia = compartir_service.compartir(session, user)
        suya = compartir_service.compartir(session, crear_usuario(session))

        assert len(mia.slug) >= 32
        assert mia.slug != suya.slug
        assert abs(len(mia.slug) - len(suya.slug)) == 0

    def test_compartir_de_nuevo_retira_el_enlace_anterior(self, session, user):
        """Dos enlaces vivos significan que uno enseña datos de hace un mes sin que nadie
        recuerde que sigue publicado."""
        vieja = compartir_service.compartir(session, user)
        compartir_service.compartir(session, user)

        with pytest.raises(NotFoundError):
            compartir_service.leer(session, vieja.slug)

    def test_revocar_apaga_el_enlace(self, session, user):
        tarjeta = compartir_service.compartir(session, user)
        compartir_service.revocar(session, user)

        with pytest.raises(NotFoundError) as error:
            compartir_service.leer(session, tarjeta.slug)
        assert error.value.code == "boleta_no_publica"

    def test_un_slug_inventado_no_existe(self, session):
        with pytest.raises(NotFoundError):
            compartir_service.leer(session, "esto-no-es-un-slug")


class TestPrivacidad:
    def test_la_tarjeta_no_lleva_datos_de_contacto(self, session, user):
        """Un enlace público que permitiera escribir a alguien sería otra cosa distinta de
        una boleta."""
        tarjeta = compartir_service.compartir(session, user)
        serializado = str(tarjeta.datos)

        assert user.email not in serializado
        assert str(user.fecha_nacimiento) not in serializado

    def test_la_tarjeta_no_lleva_los_nombres_de_los_habitos(self, session, user):
        """Los nombres describen a la persona más de lo que espera: "dejar el porno" no es
        un dato que se publique por pulsar "compartir"."""
        crear_habito(session, user, nombre="Dejar de mirar el móvil a las 3", activo=True)
        tarjeta = compartir_service.compartir(session, user)

        assert "móvil" not in str(tarjeta.datos)

    def test_la_tarjeta_no_referencia_evidencia(self, session, user):
        habito = crear_habito(session, user, activo=True)
        crear_log(session, user, habito, evidencia_hash="abc123")
        tarjeta = compartir_service.compartir(session, user)

        assert "abc123" not in str(tarjeta.datos)
        assert "evidencia_key" not in tarjeta.datos

    def test_es_una_copia_y_no_una_consulta(self, session, user):
        """Compartir una vez no puede convertirse en publicar para siempre: si el enlace
        consultara en vivo, iría enseñando cada día lo que la persona hace hoy."""
        user.racha_actual = 3
        session.add(user)
        session.commit()
        tarjeta = compartir_service.compartir(session, user)

        user.racha_actual = 99
        session.add(user)
        session.commit()

        assert compartir_service.leer(session, tarjeta.slug).datos["racha_actual"] == 3


class TestApi:
    def test_el_endpoint_publico_no_pide_sesion(self, session, client, user):
        tarjeta = compartir_service.compartir(session, user)

        respuesta = client.get(f"/api/v1/publico/boleta/{tarjeta.slug}")
        assert respuesta.status_code == 200
        assert respuesta.json()["nombre"] == (user.display_name or user.username)

    def test_una_boleta_retirada_da_404_en_publico(self, session, client, user):
        tarjeta = compartir_service.compartir(session, user)
        compartir_service.revocar(session, user)

        assert client.get(f"/api/v1/publico/boleta/{tarjeta.slug}").status_code == 404

    def test_compartir_exige_sesion(self, client):
        assert client.post("/api/v1/boleta/compartir").status_code == 401

    def test_el_ciclo_completo_por_http(self, auth_client):
        assert auth_client.get("/api/v1/boleta/compartir").json()["compartida"] is None

        creada = auth_client.post("/api/v1/boleta/compartir")
        assert creada.status_code == 201
        assert "/b/" in creada.json()["enlace"]

        assert auth_client.get("/api/v1/boleta/compartir").json()["compartida"] is not None
        assert auth_client.delete("/api/v1/boleta/compartir").status_code == 204
        assert auth_client.get("/api/v1/boleta/compartir").json()["compartida"] is None

    def test_la_tarjeta_publica_de_otra_persona_no_revela_nada_mas(self, session, client):
        otro = crear_usuario(session)
        tarjeta = compartir_service.compartir(session, otro)

        datos = client.get(f"/api/v1/publico/boleta/{tarjeta.slug}").json()
        assert set(datos) == {
            "nombre",
            "desde",
            "hasta",
            "dias_con_datos",
            "dias_perfectos",
            "cumplimiento",
            "habitos_cumplidos",
            "evidencias",
            "nivel",
            "racha_actual",
            "racha_maxima",
        }
