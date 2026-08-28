"""El bucle completo, de extremo a extremo (PROJECT.md Fase 2, tarea 10).

Crear hábito → completar con evidencia → ganar XP → subir de nivel → fallar → perder HP →
bloquearse → recuperarse. Todo por HTTP, con la sesión real y el cierre de día real.

Es el único test de la suite que recorre el producto entero. Los demás comprueban piezas;
este comprueba que las piezas encajan, que es donde fallan los sistemas que tienen todas
sus partes bien.
"""

from datetime import timedelta
from decimal import Decimal

import pytest

from app.core import game
from app.core.config import settings
from app.core.time import local_today
from app.models.enums import AccountStatus
from app.services import dayclose as dayclose_service
from tests.factories import crear_habito

PREFIJO = settings.API_V1_PREFIX


@pytest.fixture(name="tres_habitos")
def tres_habitos_fixture(session, user):
    """Tres hábitos de foto que llevan un mes contando.

    La antigüedad importa: con `activo_desde` en ayer, los días anteriores no tendrían
    ningún hábito programado y el recorrido hasta el bloqueo no restaría nada.
    """
    desde = local_today(user.timezone) - timedelta(days=30)
    return [
        crear_habito(session, user, nombre=f"Hábito {n}", activo=True, activo_desde=desde)
        for n in range(3)
    ]


def _completar(client, habit_id, foto, **campos):
    return client.post(
        f"{PREFIJO}/habits/{habit_id}/completar",
        files={"file": ("evidencia.jpg", foto(color=(20 * habit_id % 250, 90, 140)), "image/jpeg")},
        data={k: str(v) for k, v in campos.items()},
    )


class TestBucleCompleto:
    def test_del_habito_al_nivel(self, auth_client, session, user, tres_habitos, foto):
        # 1. El día empieza vacío.
        dia = auth_client.get(f"{PREFIJO}/dia").json()
        assert dia["resumen"]["programados"] == 3
        assert dia["resumen"]["pendientes"] == 3
        assert all(h["log"] is None for h in dia["habitos"])

        # 2. Se completan los tres con evidencia.
        for habit in tres_habitos:
            respuesta = _completar(auth_client, habit.id, foto, valor_metrica=20)
            assert respuesta.status_code == 201, respuesta.text
            assert respuesta.json()["evidencia_url"] is not None

        # 3. El día queda completo y el XP ya está sumado.
        dia = auth_client.get(f"{PREFIJO}/dia").json()
        assert dia["resumen"]["dia_completo"] is True
        assert dia["resumen"]["delta_hp_previsto"] == "10.00"

        perfil = auth_client.get(f"{PREFIJO}/users/me").json()
        assert perfil["xp_total"] == 3 * game.XP_PER_HABIT

        # 4. Al cerrar el día llegan el bonus, las monedas y la racha.
        session.refresh(user)
        cierre = dayclose_service.cerrar_dia(session, user, local_today(user.timezone))
        assert cierre.dia_perfecto is True

        perfil = auth_client.get(f"{PREFIJO}/users/me").json()
        assert perfil["xp_total"] == 3 * game.XP_PER_HABIT + game.XP_PERFECT_DAY_BONUS
        assert perfil["coins"] == game.COINS_PERFECT_DAY
        assert perfil["racha_actual"] == 1

    def test_de_fallar_al_bloqueo_y_de_vuelta(self, auth_client, session, user, tres_habitos, foto):
        hoy = local_today(user.timezone)

        # Cinco días sin registrar nada: −20 HP diarios hasta el bloqueo.
        for n in range(5, 0, -1):
            dayclose_service.cerrar_dia(session, user, hoy - timedelta(days=n))

        perfil = auth_client.get(f"{PREFIJO}/users/me").json()
        assert perfil["hp_actual"] == "0.00"
        assert perfil["estado_cuenta"] == AccountStatus.BLOQUEADA.value

        # Bloqueado, la tienda y el compañero se cierran…
        assert auth_client.get(f"{PREFIJO}/tienda").status_code == 403
        assert auth_client.post(f"{PREFIJO}/buddy/invitacion").status_code == 403

        # …pero registrar hábitos sigue abierto: es la única salida.
        for habit in tres_habitos:
            assert _completar(auth_client, habit.id, foto).status_code == 201

        session.refresh(user)
        dayclose_service.cerrar_dia(session, user, hoy)

        perfil = auth_client.get(f"{PREFIJO}/users/me").json()
        assert perfil["estado_cuenta"] == AccountStatus.ACTIVA.value
        assert Decimal(perfil["hp_actual"]) == Decimal(game.HP_ON_UNBLOCK)

    def test_el_aviso_de_bloqueo_llega_al_buzon(self, auth_client, session, user, tres_habitos):
        hoy = local_today(user.timezone)
        for n in range(5, 0, -1):
            dayclose_service.cerrar_dia(session, user, hoy - timedelta(days=n))

        avisos = auth_client.get(f"{PREFIJO}/notificaciones").json()
        tipos = {a["tipo"] for a in avisos["items"]}

        assert "cuenta_bloqueada" in tipos
        assert avisos["no_leidas"] > 0

    def test_la_boleta_refleja_lo_ocurrido(self, auth_client, session, user, tres_habitos, foto):
        hoy = local_today(user.timezone)
        # Ayer perfecto, anteayer a medias.
        for habit in tres_habitos:
            _completar(auth_client, habit.id, foto)
        session.refresh(user)
        dayclose_service.cerrar_dia(session, user, hoy - timedelta(days=1))
        dayclose_service.cerrar_dia(session, user, hoy)

        boleta = auth_client.get(f"{PREFIJO}/boleta").json()

        assert boleta["dias_con_datos"] >= 1
        assert boleta["hasta"] == (hoy - timedelta(days=1)).isoformat()

    def test_se_puede_deshacer_lo_de_hoy(self, auth_client, tres_habitos, foto):
        creado = _completar(auth_client, tres_habitos[0].id, foto).json()

        assert auth_client.delete(f"{PREFIJO}/habit-logs/{creado['id']}").status_code == 204

        dia = auth_client.get(f"{PREFIJO}/dia").json()
        assert dia["resumen"]["cumplidos"] == 0
        assert auth_client.get(f"{PREFIJO}/users/me").json()["xp_total"] == 0


class TestExportacionPorHttp:
    def test_el_json_se_descarga(self, auth_client, tres_habitos, foto):
        _completar(auth_client, tres_habitos[0].id, foto)
        respuesta = auth_client.get(f"{PREFIJO}/export/datos.json")

        assert respuesta.status_code == 200
        assert "attachment" in respuesta.headers["content-disposition"]
        assert respuesta.json()["usuario"]["username"]

    def test_el_csv_lleva_bom_para_que_excel_no_rompa_los_acentos(self, auth_client):
        respuesta = auth_client.get(f"{PREFIJO}/export/registros.csv")
        assert respuesta.status_code == 200
        assert respuesta.text.startswith("﻿")


class TestPanelDeModeracion:
    def test_un_usuario_normal_no_entra(self, auth_client):
        assert auth_client.get(f"{PREFIJO}/admin/cola").status_code == 403

    def test_el_admin_ve_la_cola(self, client, session):
        from app.core.security import create_token
        from tests.factories import crear_usuario

        admin = crear_usuario(session)
        admin.es_admin = True
        session.commit()

        client.headers["Authorization"] = f"Bearer {create_token(str(admin.id), 'access')}"
        respuesta = client.get(f"{PREFIJO}/admin/cola")

        assert respuesta.status_code == 200
        assert respuesta.json() == {"pendientes": 0, "items": []}


class TestReglasPublicadas:
    def test_el_frontend_puede_leer_el_balance_sin_duplicarlo(self, auth_client):
        """Recalibrar el balance no debe exigir un despliegue del frontend: las cifras se
        sirven desde aquí."""
        reglas = auth_client.get(f"{PREFIJO}/meta/game-rules").json()

        assert reglas["hp_max"] == game.HP_MAX
        assert reglas["streak_shield_cost"] == game.COST_STREAK_SHIELD
        assert reglas["rest_days_per_year"] == game.REST_DAYS_PER_YEAR
        assert reglas["difficulty_multipliers"]["dificil"] == 2.0
        assert len(reglas["leagues"]) == 5
