"""La agenda por días (ADR-045).

Lo que se defiende aquí es la frontera con el juego tanto como el comportamiento: una tarea
agendada es un plan, así que no se agenda en el pasado ni se tacha antes de tiempo, y no
toca nada de lo que el juego cuenta. El «hoy» es el día de juego (ADR-043): las pruebas que
dependen de la hora la congelan a la 01:30 de Madrid, que es donde ese día y el de
calendario no coinciden.
"""

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from freezegun import freeze_time
from sqlmodel import select

from app.core.config import settings
from app.core.errors import BadRequestError, NotFoundError
from app.core.time import local_today
from app.models.agenda import TareaAgendada
from app.services import agenda as agenda_service
from tests.factories import PASSWORD_DE_PRUEBA, crear_usuario

API = settings.API_V1_PREFIX


def _hoy(user) -> date:  # noqa: ANN001
    return local_today(user.timezone)


class TestAgendar:
    def test_una_tarea_agendada_sale_en_su_dia(self, session, user):
        manana = _hoy(user) + timedelta(days=1)
        agenda_service.agendar(session, user, manana, "  Llamar al dentista  ")

        tareas = agenda_service.listar(session, user, manana, manana)
        assert [(t.fecha, t.texto, t.hecha) for t in tareas] == [
            (manana, "Llamar al dentista", False)
        ]

    def test_se_puede_agendar_para_hoy(self, session, user):
        tarea = agenda_service.agendar(session, user, _hoy(user), "Comprar pan")
        assert tarea.fecha == _hoy(user)

    def test_no_se_agenda_en_un_dia_pasado(self, session, user):
        with pytest.raises(BadRequestError) as error:
            agenda_service.agendar(session, user, _hoy(user) - timedelta(days=1), "Tarde")
        assert error.value.code == "dia_pasado"

    def test_no_se_agenda_a_mas_de_un_ano(self, session, user):
        lejos = _hoy(user) + timedelta(days=agenda_service.DIAS_ADELANTE + 1)
        with pytest.raises(BadRequestError) as error:
            agenda_service.agendar(session, user, lejos, "Muy lejos")
        assert error.value.code == "dia_lejano"

    def test_una_tarea_en_blanco_no_pasa(self, session, user):
        with pytest.raises(BadRequestError) as error:
            agenda_service.agendar(session, user, _hoy(user), "   ")
        assert error.value.code == "tarea_vacia"

    def test_hay_un_tope_por_dia(self, session, user):
        for i in range(agenda_service.MAX_POR_DIA):
            agenda_service.agendar(session, user, _hoy(user), f"tarea {i}")

        with pytest.raises(BadRequestError) as error:
            agenda_service.agendar(session, user, _hoy(user), "una más")
        assert error.value.code == "dia_completo"

    @freeze_time("2026-10-03 23:30:00")  # 01:30 del 4 en Madrid: el día de juego es el 3
    def test_de_madrugada_hoy_sigue_siendo_ayer(self, session, user):
        """Mismo corte que el resto del panel: a la 01:30 se puede agendar para «hoy», el 3."""
        tarea = agenda_service.agendar(session, user, date(2026, 10, 3), "Antes de dormir")
        assert tarea.fecha == date(2026, 10, 3)


class TestMarcar:
    def test_se_tacha_y_se_destacha(self, session, user):
        tarea = agenda_service.agendar(session, user, _hoy(user), "Comprar pan")

        assert agenda_service.marcar(session, user, tarea.id, True).hecha
        assert not agenda_service.marcar(session, user, tarea.id, False).hecha

    def test_tachar_dos_veces_no_mueve_la_hora(self, session, user):
        tarea = agenda_service.agendar(session, user, _hoy(user), "Comprar pan")
        primera = agenda_service.marcar(session, user, tarea.id, True).hecha_en

        assert agenda_service.marcar(session, user, tarea.id, True).hecha_en == primera

    def test_no_se_tacha_lo_que_aun_no_ha_llegado(self, session, user):
        tarea = agenda_service.agendar(session, user, _hoy(user) + timedelta(days=2), "Luego")

        with pytest.raises(BadRequestError) as error:
            agenda_service.marcar(session, user, tarea.id, True)
        assert error.value.code == "dia_futuro"

    def test_lo_de_un_dia_pasado_se_puede_tachar(self, session, user):
        """Agendada para ayer cuando ayer era hoy: tacharla tarde es legítimo."""
        tarea = TareaAgendada(user_id=user.id, fecha=_hoy(user) - timedelta(days=1), texto="x")
        session.add(tarea)
        session.commit()

        assert agenda_service.marcar(session, user, tarea.id, True).hecha


class TestDeOtraPersona:
    def test_no_se_ve_ni_se_toca_la_agenda_ajena(self, session, user):
        tarea = agenda_service.agendar(session, user, _hoy(user), "Mía")
        otra = crear_usuario(session)

        assert agenda_service.listar(session, otra, _hoy(user), _hoy(user)) == []
        for accion in (
            lambda: agenda_service.marcar(session, otra, tarea.id, True),
            lambda: agenda_service.quitar(session, otra, tarea.id),
        ):
            with pytest.raises(NotFoundError) as error:
                accion()
            assert error.value.code == "tarea_no_encontrada"


class TestListar:
    def test_sale_ordenada_por_dia(self, session, user):
        hoy = _hoy(user)
        agenda_service.agendar(session, user, hoy + timedelta(days=3), "tercero")
        agenda_service.agendar(session, user, hoy, "primero")
        agenda_service.agendar(session, user, hoy + timedelta(days=1), "segundo")

        tareas = agenda_service.listar(session, user, hoy, hoy + timedelta(days=10))
        assert [t.texto for t in tareas] == ["primero", "segundo", "tercero"]

    def test_un_tramo_al_reves_no_pasa(self, session, user):
        with pytest.raises(BadRequestError) as error:
            agenda_service.listar(session, user, _hoy(user), _hoy(user) - timedelta(days=1))
        assert error.value.code == "tramo_invertido"

    def test_un_tramo_demasiado_largo_no_pasa(self, session, user):
        desde = _hoy(user)
        hasta = desde + timedelta(days=agenda_service.TRAMO_MAX_DIAS + 1)
        with pytest.raises(BadRequestError) as error:
            agenda_service.listar(session, user, desde, hasta)
        assert error.value.code == "tramo_demasiado_largo"


class TestApi:
    def test_el_ciclo_entero(self, auth_client, user):
        hoy = _hoy(user).isoformat()

        creada = auth_client.post(f"{API}/agenda", json={"fecha": hoy, "texto": "Correr"})
        assert creada.status_code == 201
        tarea_id = creada.json()["id"]

        tachada = auth_client.patch(f"{API}/agenda/{tarea_id}", json={"hecha": True})
        assert tachada.json()["hecha"] is True

        lista = auth_client.get(f"{API}/agenda", params={"desde": hoy, "hasta": hoy})
        assert lista.json() == [{"id": tarea_id, "fecha": hoy, "texto": "Correr", "hecha": True}]

        assert auth_client.delete(f"{API}/agenda/{tarea_id}").status_code == 204
        assert auth_client.get(f"{API}/agenda", params={"desde": hoy, "hasta": hoy}).json() == []

    def test_los_errores_llevan_su_codigo(self, auth_client, user):
        ayer = (_hoy(user) - timedelta(days=1)).isoformat()
        respuesta = auth_client.post(f"{API}/agenda", json={"fecha": ayer, "texto": "x"})
        assert respuesta.status_code == 400
        assert respuesta.json()["code"] == "dia_pasado"

    def test_necesita_sesion(self, client):
        assert client.get(f"{API}/agenda?desde=2026-10-01&hasta=2026-10-02").status_code == 401

    def test_no_toca_el_juego(self, auth_client, session, user):
        """Ni XP, ni vida, ni el resumen del día: agendar y tachar no mueve nada de eso."""
        antes = (user.xp_total, user.hp_actual, user.racha_actual)
        dia_antes = auth_client.get(f"{API}/dia").json()["resumen"]

        tarea = auth_client.post(
            f"{API}/agenda", json={"fecha": _hoy(user).isoformat(), "texto": "Algo"}
        ).json()
        auth_client.patch(f"{API}/agenda/{tarea['id']}", json={"hecha": True})

        session.refresh(user)
        assert (user.xp_total, user.hp_actual, user.racha_actual) == antes
        assert auth_client.get(f"{API}/dia").json()["resumen"] == dia_antes


class TestDatosDeLaPersona:
    def test_sale_en_la_exportacion(self, auth_client, session, user):
        agenda_service.agendar(session, user, _hoy(user), "Llamar al dentista")

        datos = auth_client.get(f"{API}/export/datos.json").json()
        assert [t["texto"] for t in datos["agenda"]] == ["Llamar al dentista"]

    def test_se_borra_con_la_cuenta(self, auth_client, session, user):
        agenda_service.agendar(session, user, _hoy(user), "Algo")
        user_id = user.id

        with patch("app.storage.client.delete_prefix", return_value=0):
            respuesta = auth_client.request(
                "DELETE", f"{API}/users/me", json={"password": PASSWORD_DE_PRUEBA}
            )

        assert respuesta.status_code == 200
        session.expire_all()
        restantes = session.exec(
            select(TareaAgendada).where(TareaAgendada.user_id == user_id)
        ).all()
        assert restantes == []
