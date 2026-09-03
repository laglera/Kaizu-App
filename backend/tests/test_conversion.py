"""El embudo de free a premium (Fase 5, tarea 4).

Lo que se prueba es que las cifras cuenten lo que dicen contar. Un panel de conversión que
suma mal no da un error: da una decisión de negocio equivocada, que es peor porque nadie
la revisa.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.enums import EstadoSuscripcion
from app.services import conversion as conversion_service
from tests.factories import crear_usuario, hacer_premium


def cerrar_dia(session, user, dia):  # noqa: ANN001
    """Una fila de cierre puesta a mano: es lo que marca a alguien como activo."""
    from decimal import Decimal

    from app.models.day_close import DayClose

    session.add(
        DayClose(
            user_id=user.id,
            fecha_local=dia,
            habitos_programados=2,
            habitos_cumplidos=2,
            hp_antes=Decimal(100),
            hp_despues=Decimal(100),
            delta_hp=Decimal(0),
            racha_antes=0,
            racha_resultante=0,
        )
    )
    session.commit()


@pytest.fixture(name="admin")
def admin_fixture(session, user):
    user.es_admin = True
    session.add(user)
    session.commit()
    return user


def test_sin_nadie_las_tasas_son_cero_y_no_revientan(session):
    """Dividir entre cero en un panel es una excepción que tapa la única cifra que la
    pantalla tenía que enseñar."""
    datos = conversion_service.conversion(session)

    assert datos.usuarios == 0
    assert datos.tasa_sobre_usuarios == 0.0
    assert datos.tasa_sobre_activos == 0.0


def test_cuenta_usuarios_verificados_y_premium(session, user):
    crear_usuario(session, verificado=False)
    hacer_premium(session, user)

    datos = conversion_service.conversion(session)

    assert datos.usuarios == 2
    assert datos.verificados == 1
    assert datos.premium == 1
    assert datos.tasa_sobre_usuarios == 50.0


def test_una_suscripcion_caducada_no_cuenta_como_premium(session, user):
    hacer_premium(session, user, dias=-1)
    assert conversion_service.conversion(session).premium == 0


def test_los_activos_son_los_que_han_cerrado_algun_dia(session, user):
    """El denominador honesto: quien se registró y no volvió nunca no es alguien que haya
    decidido no pagar."""
    crear_usuario(session)
    cerrar_dia(session, user, datetime.now(UTC).date() - timedelta(days=1))
    hacer_premium(session, user)

    datos = conversion_service.conversion(session)

    assert datos.usuarios == 2
    assert datos.activos == 1
    assert datos.tasa_sobre_activos == 100.0


def test_las_cancelaciones_pendientes_avisan_antes_de_la_baja(session, user):
    hacer_premium(session, user, cancelar_al_final=True)

    datos = conversion_service.conversion(session)

    assert datos.premium == 1
    assert datos.cancelaciones_pendientes == 1
    assert datos.bajas == 0


def test_los_impagos_se_cuentan_aparte_sin_dejar_de_ser_premium(session, user):
    hacer_premium(session, user, estado=EstadoSuscripcion.IMPAGADA)

    datos = conversion_service.conversion(session)

    assert datos.premium == 1
    assert datos.impagadas == 1


def test_una_baja_consumada_cuenta_como_baja_y_no_como_premium(session, user):
    hacer_premium(session, user, dias=-3, estado=EstadoSuscripcion.CANCELADA)

    datos = conversion_service.conversion(session)

    assert datos.premium == 0
    assert datos.bajas == 1


def test_una_baja_vieja_no_ensucia_la_ventana(session, user):
    """Fuera de los treinta días ya no cuenta: comparar cifras de ventanas distintas es la
    forma más fácil de sacar una conclusión falsa."""
    hacer_premium(session, user, dias=-90, estado=EstadoSuscripcion.CANCELADA)

    assert conversion_service.conversion(session).bajas == 0


def test_el_desglose_por_plan_suma_los_premium(session, user):
    from app.models.enums import PlanPremium

    otro = crear_usuario(session)
    hacer_premium(session, user, plan=PlanPremium.MENSUAL)
    hacer_premium(session, otro, plan=PlanPremium.ANUAL)

    datos = conversion_service.conversion(session)

    assert datos.por_plan == {"mensual": 1, "anual": 1}
    assert sum(datos.por_plan.values()) == datos.premium


class TestEndpoint:
    def test_quien_no_modera_no_ve_las_cifras_del_negocio(self, auth_client):
        respuesta = auth_client.get("/api/v1/admin/conversion")
        assert respuesta.status_code == 403

    def test_el_panel_responde_con_el_embudo(self, auth_client, session, admin):
        hacer_premium(session, admin)
        respuesta = auth_client.get("/api/v1/admin/conversion")

        assert respuesta.status_code == 200
        cuerpo = respuesta.json()
        assert cuerpo["premium"] == 1
        assert cuerpo["ventana_dias"] == 30
