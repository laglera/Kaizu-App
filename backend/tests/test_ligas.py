"""Ligas por temporada (PROJECT.md §7, Fase 3, tarea 3).

Lo que se prueba aquí es sobre todo la aritmética de ascensos, porque es donde una
competición se rompe sin que nadie lo note: cupos que vacían una división entera cada
semana, ascensos de quien no jugó, o un cierre que se ejecuta dos veces y sube a alguien
dos divisiones de golpe.
"""

from datetime import date, timedelta

import pytest
from sqlmodel import select

from app.core import game
from app.models.enums import Division, MovimientoDivision
from app.models.season import SeasonEntry
from app.services import ligas as ligas_service
from tests.factories import crear_habito, crear_log, crear_usuario


@pytest.fixture(name="temporada")
def temporada_fixture(session):
    return ligas_service.temporada_actual(session)


def _con_xp(session, temporada, xp: int, dia: date | None = None):
    """Un usuario con XP dentro de la temporada, ganado como lo gana el juego: registrando
    evidencia. Sumarlo a mano en `xp_total` no probaría nada, porque la clasificación no
    lee ese campo."""
    usuario = crear_usuario(session)
    habito = crear_habito(session, usuario, activo=True)
    crear_log(
        session,
        usuario,
        habito,
        fecha_local=dia or temporada.inicio,
        xp_otorgado=xp,
    )
    return usuario


def _inscribir_en(session, usuario, temporada, division: Division):
    """Inscribe directamente en una división concreta. Todo el mundo entra en bronce por
    diseño, así que probar lo que pasa más arriba exige colocarlo a mano."""
    entrada = ligas_service.inscripcion(session, usuario, temporada)
    entrada.division = division
    session.add(entrada)
    session.commit()
    return entrada


class TestTemporada:
    def test_la_semana_va_de_lunes_a_domingo(self):
        inicio, fin = ligas_service.semana_de(date(2026, 9, 2))  # un miércoles
        assert inicio == date(2026, 8, 31)
        assert fin == date(2026, 9, 6)
        assert (fin - inicio).days == game.SEASON_DAYS - 1

    def test_se_crea_una_sola_por_semana(self, session):
        primera = ligas_service.temporada_actual(session)
        segunda = ligas_service.temporada_actual(session)
        assert primera.id == segunda.id
        assert primera.numero == 1

    def test_todos_empiezan_en_bronce(self, session, user, temporada):
        entrada = ligas_service.inscripcion(session, user, temporada)
        assert entrada.division is Division.BRONCE

    def test_inscribirse_dos_veces_no_duplica(self, session, user, temporada):
        primera = ligas_service.inscripcion(session, user, temporada)
        segunda = ligas_service.inscripcion(session, user, temporada)
        assert primera.id == segunda.id


class TestXp:
    def test_cuenta_el_xp_de_la_semana_y_no_el_total(self, session, temporada):
        """El acumulado premiaría a quien lleva más tiempo jugando, no a quien lo está
        haciendo bien ahora."""
        usuario = crear_usuario(session)
        habito = crear_habito(session, usuario, activo=True)
        crear_log(session, usuario, habito, fecha_local=temporada.inicio, xp_otorgado=30)
        # Un registro de la semana anterior: no cuenta.
        otro = crear_habito(session, usuario, nombre="Otro", activo=True)
        crear_log(
            session, usuario, otro, fecha_local=temporada.inicio - timedelta(days=3), xp_otorgado=99
        )

        assert ligas_service.xp_en(session, usuario, temporada) == 30

    def test_la_evidencia_retirada_deja_de_contar(self, session, temporada):
        """El XP se calcula al leer justo para esto: un contador incremental habría que
        tocarlo también al revocar, y el primero que se olvidara premiaría una trampa ya
        retirada."""
        usuario = crear_usuario(session)
        habito = crear_habito(session, usuario, activo=True)
        log = crear_log(session, usuario, habito, fecha_local=temporada.inicio, xp_otorgado=30)
        assert ligas_service.xp_en(session, usuario, temporada) == 30

        log.xp_otorgado = 0  # lo que hace el rechazo, del jurado o de moderación
        session.add(log)
        session.commit()

        assert ligas_service.xp_en(session, usuario, temporada) == 0


class TestClasificacion:
    def test_ordena_por_xp_descendente(self, session, temporada):
        flojo = _con_xp(session, temporada, 10)
        fuerte = _con_xp(session, temporada, 50)
        medio = _con_xp(session, temporada, 30)
        for u in (flojo, fuerte, medio):
            ligas_service.inscripcion(session, u, temporada)

        tabla = ligas_service.clasificacion(session, temporada, Division.BRONCE)
        assert [u.id for u, _ in tabla] == [fuerte.id, medio.id, flojo.id]

    def test_desempata_por_racha(self, session, temporada):
        """Hace falta un desempate estable, y el alfabético premiaría el nombre."""
        uno = _con_xp(session, temporada, 20)
        dos = _con_xp(session, temporada, 20)
        dos.racha_actual = 9
        session.add(dos)
        session.commit()
        for u in (uno, dos):
            ligas_service.inscripcion(session, u, temporada)

        tabla = ligas_service.clasificacion(session, temporada, Division.BRONCE)
        assert tabla[0][0].id == dos.id


class TestCupos:
    def test_con_menos_de_tres_no_se_mueve_nadie(self):
        """En un grupo de dos, subir al primero y bajar al segundo vacía la división cada
        semana por aritmética y no por mérito."""
        assert ligas_service.cupos(2) == (0, 0)
        assert ligas_service.cupos(1) == (0, 0)

    def test_siempre_sube_alguien_a_partir_de_tres(self):
        suben, bajan = ligas_service.cupos(3)
        assert suben >= 1
        assert bajan >= 1

    def test_subir_es_mas_facil_que_bajar(self):
        suben, bajan = ligas_service.cupos(10)
        assert suben > bajan


class TestCierre:
    def test_los_primeros_suben_y_los_ultimos_bajan(self, session, temporada):
        """En plata y no en bronce: de la división más baja no se puede caer, así que ahí
        el descenso no se puede observar."""
        usuarios = [_con_xp(session, temporada, xp) for xp in (100, 80, 60, 40, 20)]
        for u in usuarios:
            _inscribir_en(session, u, temporada, Division.PLATA)

        ligas_service.cerrar_temporada(session, temporada)

        entradas = {
            e.user_id: e
            for e in session.exec(
                select(SeasonEntry).where(SeasonEntry.season_id == temporada.id)
            ).all()
        }
        assert entradas[usuarios[0].id].movimiento is MovimientoDivision.SUBE
        assert entradas[usuarios[0].id].posicion == 1
        assert entradas[usuarios[-1].id].movimiento is MovimientoDivision.BAJA
        assert entradas[usuarios[-1].id].posicion == 5

    def test_nadie_sube_con_la_temporada_en_blanco(self, session, temporada):
        """Sin esto, en una división de gente inactiva ascendería quien no hizo nada."""
        usuarios = [crear_usuario(session) for _ in range(3)]
        for u in usuarios:
            ligas_service.inscripcion(session, u, temporada)

        ligas_service.cerrar_temporada(session, temporada)

        entradas = session.exec(
            select(SeasonEntry).where(SeasonEntry.season_id == temporada.id)
        ).all()
        assert all(e.movimiento is not MovimientoDivision.SUBE for e in entradas)

    def test_de_bronce_no_se_baja(self, session, temporada):
        usuarios = [_con_xp(session, temporada, xp) for xp in (30, 20, 10)]
        for u in usuarios:
            ligas_service.inscripcion(session, u, temporada)

        ligas_service.cerrar_temporada(session, temporada)

        ultimo = session.exec(
            select(SeasonEntry).where(
                SeasonEntry.season_id == temporada.id, SeasonEntry.user_id == usuarios[-1].id
            )
        ).first()
        assert ultimo.movimiento is not MovimientoDivision.BAJA

    def test_cerrar_dos_veces_no_mueve_a_nadie_dos_veces(self, session, temporada):
        usuarios = [_con_xp(session, temporada, xp) for xp in (100, 80, 60)]
        for u in usuarios:
            ligas_service.inscripcion(session, u, temporada)

        primero = ligas_service.cerrar_temporada(session, temporada)
        segundo = ligas_service.cerrar_temporada(session, temporada)

        assert primero > 0
        assert segundo == 0

    def test_el_xp_final_queda_congelado(self, session, temporada):
        usuarios = [_con_xp(session, temporada, xp) for xp in (100, 80, 60)]
        for u in usuarios:
            ligas_service.inscripcion(session, u, temporada)
        ligas_service.cerrar_temporada(session, temporada)

        habito = crear_habito(session, usuarios[0], nombre="Tardío", activo=True)
        crear_log(session, usuarios[0], habito, fecha_local=temporada.fin, xp_otorgado=500)

        entrada = session.exec(
            select(SeasonEntry).where(
                SeasonEntry.season_id == temporada.id, SeasonEntry.user_id == usuarios[0].id
            )
        ).first()
        assert entrada.xp_final == 100

    def test_la_division_se_hereda_de_la_temporada_anterior(self, session, temporada):
        campeon = _con_xp(session, temporada, 100)
        for u in [campeon, _con_xp(session, temporada, 50), _con_xp(session, temporada, 10)]:
            ligas_service.inscripcion(session, u, temporada)
        ligas_service.cerrar_temporada(session, temporada)

        siguiente = ligas_service.temporada_actual(session, temporada.fin + timedelta(days=1))
        entrada = ligas_service.inscripcion(session, campeon, siguiente)
        assert entrada.division is Division.PLATA


class TestApi:
    def test_entrar_en_la_pantalla_inscribe(self, auth_client):
        """Pedir además un botón de "unirme" sería un trámite sin decisión detrás."""
        respuesta = auth_client.get("/api/v1/liga")
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert datos["division"] == "bronce"
        assert datos["mi_posicion"] == 1
        assert datos["abierta"] is True

    def test_sin_temporadas_cerradas_no_hay_anterior(self, auth_client):
        assert auth_client.get("/api/v1/liga/anterior").json() is None

    def test_hace_falta_sesion(self, client):
        assert client.get("/api/v1/liga").status_code == 401
