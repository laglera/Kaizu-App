"""Insignias (PROJECT.md §7, Fase 3, tarea 5).

Dos propiedades sostienen todo el diseño y por eso son la mitad de los tests: se concede
por **estado** y no por evento —así una llamada perdida solo retrasa la insignia, y un
logro nuevo se reparte solo a quien ya cumplía—, y **nunca se retira**, porque lo que se
consiguió se consiguió.
"""

import pytest

from app.core.achievements import CATALOGO, METRICAS
from app.models.achievement import UserAchievement
from app.services import logros as logros_service
from tests.factories import crear_habito, crear_log, crear_usuario


class TestCatalogo:
    def test_todos_los_slugs_son_unicos(self):
        slugs = [logro.slug for logro in CATALOGO]
        assert len(slugs) == len(set(slugs))

    def test_toda_metrica_del_catalogo_se_sabe_calcular(self, session, user):
        """Un logro con una métrica que el servicio no calcula nunca se concedería, y el
        fallo sería invisible: la insignia simplemente no saldría jamás."""
        conocidas = set(logros_service.metricas(session, user))
        assert conocidas == set(METRICAS)
        for logro in CATALOGO:
            assert logro.metrica in conocidas, logro.slug

    def test_ningun_umbral_es_gratis(self):
        assert all(logro.umbral >= 1 for logro in CATALOGO)


class TestConcesion:
    def test_la_primera_evidencia_desbloquea(self, session, user):
        habito = crear_habito(session, user, activo=True)
        crear_log(session, user, habito)

        nuevos = logros_service.evaluar(session, user)
        assert "primera-evidencia" in {logro.slug for logro in nuevos}

    def test_sin_cumplir_nada_no_se_concede_nada(self, session, user):
        assert logros_service.evaluar(session, user) == []

    def test_no_se_concede_dos_veces(self, session, user):
        habito = crear_habito(session, user, activo=True)
        crear_log(session, user, habito)

        primera = logros_service.evaluar(session, user)
        segunda = logros_service.evaluar(session, user)

        assert primera != []
        assert segunda == []

    def test_se_concede_por_estado_y_no_por_evento(self, session, user):
        """Nadie avisó al evaluador de que la racha subió: la mira él."""
        user.racha_maxima = 30
        session.add(user)
        session.commit()

        slugs = {logro.slug for logro in logros_service.evaluar(session, user)}
        assert {"racha-7", "racha-30"} <= slugs
        assert "racha-100" not in slugs

    def test_una_insignia_no_se_retira_al_caer_la_racha(self, session, user):
        user.racha_maxima = 7
        session.add(user)
        session.commit()
        logros_service.evaluar(session, user)

        user.racha_actual = 0
        user.racha_maxima = 7  # la máxima histórica no baja, y la insignia tampoco
        session.add(user)
        session.commit()
        logros_service.evaluar(session, user)

        assert "racha-7" in {a.slug for a in logros_service.desbloqueados(session, user)}

    def test_la_evidencia_rechazada_no_cuenta_para_las_insignias(self, session, user):
        from app.models.enums import LogStatus

        habito = crear_habito(session, user, activo=True)
        log = crear_log(session, user, habito, estado=LogStatus.RECHAZADO)
        assert log.estado is LogStatus.RECHAZADO

        assert logros_service.metricas(session, user)["evidencias"] == 0

    def test_un_fallo_evaluando_no_tumba_la_operacion(self, session, user, monkeypatch):
        """Registrar una evidencia no puede fallar porque el reparto de insignias tuviera
        un mal día."""

        def explota(*_args, **_kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(logros_service, "evaluar", explota)
        logros_service.evaluar_silencioso(session, user)  # no lanza


class TestProgreso:
    def test_el_catalogo_trae_el_progreso_de_lo_bloqueado(self, session, user):
        """ "45 de 100" es lo que convierte una lista de insignias grises en algo que se
        puede perseguir."""
        user.racha_maxima = 45
        session.add(user)
        session.commit()

        estado = {
            logro.slug: (tiene, progreso)
            for logro, tiene, progreso in logros_service.catalogo_con_estado(session, user)
        }
        assert estado["racha-100"] == (False, 45)

    def test_el_progreso_no_supera_el_umbral(self, session, user):
        user.racha_maxima = 500
        session.add(user)
        session.commit()

        estado = dict(
            (logro.slug, progreso)
            for logro, _, progreso in logros_service.catalogo_con_estado(session, user)
        )
        assert estado["racha-100"] == 100


class TestApi:
    def test_el_catalogo_sale_entero_con_su_estado(self, auth_client):
        respuesta = auth_client.get("/api/v1/logros")
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert datos["total"] == len(CATALOGO)
        assert datos["desbloqueados"] == 0
        assert {"slug", "nombre", "progreso", "umbral"} <= set(datos["items"][0])

    def test_consultar_concede_lo_que_ya_se_cumplia(self, session, auth_client, user):
        """Es lo que permite añadir un logro al catálogo sin migración: la próxima lectura
        lo reparte a quien lleva meses cumpliendo la condición."""
        user.racha_maxima = 7
        session.add(user)
        session.commit()

        datos = auth_client.get("/api/v1/logros").json()
        assert datos["desbloqueados"] >= 1
        assert session.query(UserAchievement).count() >= 1

    def test_hace_falta_sesion(self, client):
        assert client.get("/api/v1/logros").status_code == 401
