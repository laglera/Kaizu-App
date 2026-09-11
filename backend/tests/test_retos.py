"""Retos entre amigos (PROJECT.md §7, Fase 3, tarea 4).

Lo que importa aquí son las reglas que hacen que un reto signifique algo: que el plazo
empiece cuando alguien acepta y no cuando la invitación se manda, que abandonar cueste la
derrota, y que el marcador se lea de la evidencia real —de modo que retirar una foto
descuente el día sin que nadie tenga que acordarse—.
"""

from datetime import timedelta

import pytest

from app.core import game
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.time import local_today
from app.db.types import utcnow
from app.models.enums import ChallengeStatus, LogStatus
from app.services import retos as retos_service
from tests.factories import crear_habito, crear_log, crear_usuario


@pytest.fixture(name="rival")
def rival_fixture(session):
    return crear_usuario(session)


@pytest.fixture(name="habito_mio")
def habito_mio_fixture(session, user):
    return crear_habito(session, user, activo=True)


@pytest.fixture(name="habito_rival")
def habito_rival_fixture(session, rival):
    return crear_habito(session, rival, nombre="Correr", activo=True)


def _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=7):
    _, codigo = retos_service.crear(session, user, habito_mio, "Veinte días corriendo", dias)
    return retos_service.aceptar(session, rival, codigo, habito_rival)


class TestCrear:
    def test_el_codigo_no_se_guarda_en_claro(self, session, user, habito_mio):
        reto, codigo = retos_service.crear(session, user, habito_mio, "Un reto", 7)
        assert reto.codigo_hash != codigo
        assert len(reto.codigo_hash) == 64

    def test_el_reto_no_empieza_hasta_que_alguien_acepta(self, session, user, habito_mio):
        """Un reto que contara desde que se manda el enlace regalaría días a quien lo
        mandó, porque la invitación puede dormir dos días en un chat."""
        reto, _ = retos_service.crear(session, user, habito_mio, "Un reto", 7)
        assert reto.estado is ChallengeStatus.PENDIENTE
        assert reto.inicio is None
        assert reto.fin is None

    def test_la_duracion_tiene_limites(self, session, user, habito_mio):
        with pytest.raises(BadRequestError):
            retos_service.crear(session, user, habito_mio, "Un reto", game.CHALLENGE_MAX_DAYS + 1)
        with pytest.raises(BadRequestError):
            retos_service.crear(session, user, habito_mio, "Un reto", 1)

    def test_no_se_reta_con_el_habito_de_otro(self, session, user, habito_rival):
        with pytest.raises(NotFoundError) as error:
            retos_service.crear(session, user, habito_rival, "Un reto", 7)
        assert error.value.code == "habito_no_encontrado"

    def test_crear_otro_invalida_la_invitacion_anterior(
        self, session, user, rival, habito_mio, habito_rival
    ):
        _, viejo = retos_service.crear(session, user, habito_mio, "El primero", 7)
        retos_service.crear(session, user, habito_mio, "El segundo", 7)

        with pytest.raises(NotFoundError):
            retos_service.aceptar(session, rival, viejo, habito_rival)


class TestAceptar:
    def test_el_plazo_arranca_el_día_siguiente_a_aceptar(
        self, session, user, rival, habito_mio, habito_rival
    ):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=7)

        assert reto.estado is ChallengeStatus.ACTIVO
        assert reto.inicio == local_today(rival.timezone) + timedelta(days=1)
        assert (reto.fin - reto.inicio).days == 6  # siete días contando el primero

    def test_lo_registrado_antes_de_aceptar_no_cuenta(
        self, session, user, rival, habito_mio, habito_rival
    ):
        """El retador corrió esta mañana y el reto llega por la tarde: esa carrera no es
        parte del reto, y con el plazo empezando hoy le daba un día de ventaja."""
        crear_log(session, user, habito_mio, fecha_local=local_today(user.timezone))

        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=7)

        assert retos_service.dias_cumplidos(session, reto, user.id) == 0

    def test_cada_uno_entra_con_su_habito(self, session, user, rival, habito_mio, habito_rival):
        """Compartir un hábito obligaría a decidir cuál de los dos manda, y el criterio de
        éxito es de quien lo escribió."""
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival)

        assert reto.habito_de(user.id) == habito_mio.id
        assert reto.habito_de(rival.id) == habito_rival.id

    def test_nadie_se_reta_a_si_mismo(self, session, user, habito_mio):
        _, codigo = retos_service.crear(session, user, habito_mio, "Un reto", 7)
        with pytest.raises(ConflictError) as error:
            retos_service.aceptar(session, user, codigo, habito_mio)
        assert error.value.code == "reto_propio"

    def test_solo_un_reto_a_la_vez(self, session, user, rival, habito_mio, habito_rival):
        """Tres retos simultáneos son cinco hábitos disfrazados de competición."""
        _reto_en_marcha(session, user, rival, habito_mio, habito_rival)
        otro = crear_habito(session, user, nombre="Otro", activo=True)

        with pytest.raises(ConflictError) as error:
            retos_service.crear(session, user, otro, "Otro reto", 7)
        assert error.value.code == "reto_en_curso"

    def test_un_enlace_caducado_no_sirve(self, session, user, rival, habito_mio, habito_rival):
        reto, codigo = retos_service.crear(session, user, habito_mio, "Un reto", 7)
        reto.creado_en = utcnow() - timedelta(hours=game.CHALLENGE_INVITE_TTL_HOURS + 1)
        session.add(reto)
        session.commit()

        with pytest.raises(NotFoundError):
            retos_service.aceptar(session, rival, codigo, habito_rival)

    def test_un_reto_ya_aceptado_no_admite_a_un_tercero(
        self, session, user, rival, habito_mio, habito_rival
    ):
        _, codigo = retos_service.crear(session, user, habito_mio, "Un reto", 7)
        retos_service.aceptar(session, rival, codigo, habito_rival)

        tercero = crear_usuario(session)
        suyo = crear_habito(session, tercero, activo=True)
        with pytest.raises(NotFoundError):
            retos_service.aceptar(session, tercero, codigo, suyo)


class TestMarcador:
    def test_cuenta_los_dias_con_evidencia(self, session, user, rival, habito_mio, habito_rival):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival)
        for dia in range(3):
            crear_log(session, user, habito_mio, fecha_local=reto.inicio + timedelta(days=dia))

        assert retos_service.dias_cumplidos(session, reto, user.id) == 3
        assert retos_service.dias_cumplidos(session, reto, rival.id) == 0

    def test_la_evidencia_rechazada_no_cuenta(self, session, user, rival, habito_mio, habito_rival):
        """Se lee de la evidencia real justo para esto: un contador incremental habría que
        corregirlo desde el jurado y desde moderación."""
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival)
        log = crear_log(session, user, habito_mio, fecha_local=reto.inicio)
        assert retos_service.dias_cumplidos(session, reto, user.id) == 1

        log.estado = LogStatus.RECHAZADO
        session.add(log)
        session.commit()

        assert retos_service.dias_cumplidos(session, reto, user.id) == 0

    def test_lo_de_fuera_del_plazo_no_cuenta(self, session, user, rival, habito_mio, habito_rival):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival)
        crear_log(session, user, habito_mio, fecha_local=reto.inicio - timedelta(days=1))

        assert retos_service.dias_cumplidos(session, reto, user.id) == 0


class TestCierre:
    def test_gana_quien_mas_dias_cumplio(self, session, user, rival, habito_mio, habito_rival):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=3)
        for dia in range(3):
            crear_log(session, user, habito_mio, fecha_local=reto.inicio + timedelta(days=dia))
        crear_log(session, rival, habito_rival, fecha_local=reto.inicio)

        cerrados = retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=2))

        session.refresh(reto)
        assert cerrados == 1
        assert reto.estado is ChallengeStatus.TERMINADO
        assert reto.ganador_id == user.id

    def test_el_empate_es_un_resultado_normal(self, session, user, rival, habito_mio, habito_rival):
        """Dos personas que cumplen los tres días han hecho las dos lo que se propusieron;
        desempatar con un criterio inventado convertiría el reto en una lotería."""
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=3)
        for dia in range(2):
            crear_log(session, user, habito_mio, fecha_local=reto.inicio + timedelta(days=dia))
            crear_log(session, rival, habito_rival, fecha_local=reto.inicio + timedelta(days=dia))

        retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=2))

        session.refresh(reto)
        assert reto.estado is ChallengeStatus.TERMINADO
        assert reto.ganador_id is None

    def test_no_se_cierra_mientras_alguien_sigue_en_su_último_día(self, session, user, habito_mio):
        """El job pasa en UTC y `fin` es un día local: a las 00:00 UTC del día siguiente,
        en Ciudad de México quedan diez horas del último día, y lo que registrase en
        ellas se quedaba fuera de un resultado ya decidido."""
        mexicana = crear_usuario(session, timezone="America/Mexico_City")
        suyo = crear_habito(session, mexicana, nombre="Correr", activo=True)
        reto = _reto_en_marcha(session, user, mexicana, habito_mio, suyo, dias=3)

        assert retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=1)) == 0
        assert retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=2)) == 1

    def test_un_reto_en_plazo_no_se_cierra(self, session, user, rival, habito_mio, habito_rival):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=7)
        assert retos_service.cerrar_vencidos(session, reto.inicio) == 0

    def test_quien_abandona_pierde(self, session, user, rival, habito_mio, habito_rival):
        """Si abandonar quedara en empate, sería la salida obvia de todo el que va
        perdiendo."""
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival)
        retos_service.abandonar(session, user, reto)

        session.refresh(reto)
        assert reto.estado is ChallengeStatus.TERMINADO
        assert reto.ganador_id == rival.id

    def test_cerrar_dos_veces_no_cambia_el_resultado(
        self, session, user, rival, habito_mio, habito_rival
    ):
        reto = _reto_en_marcha(session, user, rival, habito_mio, habito_rival, dias=3)
        crear_log(session, user, habito_mio, fecha_local=reto.inicio)

        retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=2))
        segundo = retos_service.cerrar_vencidos(session, reto.fin + timedelta(days=2))

        session.refresh(reto)
        assert segundo == 0
        assert reto.ganador_id == user.id


class TestApi:
    def test_sin_retos_el_estado_viene_vacio(self, auth_client):
        respuesta = auth_client.get("/api/v1/retos")
        assert respuesta.status_code == 200
        assert respuesta.json() == {"activo": None, "invitacion_abierta": None, "historial": []}

    def test_crear_devuelve_el_enlace(self, session, auth_client, user):
        habito = crear_habito(session, user, activo=True)
        creado = auth_client.post(
            "/api/v1/retos", json={"titulo": "Diez días", "habito_id": habito.id, "dias": 10}
        )
        assert creado.status_code == 201
        assert "/retos/invitacion/" in creado.json()["enlace"]

    def test_el_estado_no_reexpone_el_codigo(self, session, auth_client, user):
        habito = crear_habito(session, user, activo=True)
        auth_client.post(
            "/api/v1/retos", json={"titulo": "Diez días", "habito_id": habito.id, "dias": 10}
        )
        abierta = auth_client.get("/api/v1/retos").json()["invitacion_abierta"]
        assert abierta["codigo"] == ""

    def test_hace_falta_sesion(self, client):
        assert client.get("/api/v1/retos").status_code == 401
