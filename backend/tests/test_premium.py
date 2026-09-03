"""El tier premium: qué desbloquea, qué no, y cuándo deja de estar activo (Fase 5).

Lo que más se prueba aquí no es lo que premium da, sino lo que **no** da y cuándo deja de
darlo: el estado no se guarda, se calcula al leer (ADR-019 aplicado a la suscripción), y
una fecha mal comparada convierte a un exsuscriptor en suscriptor eterno.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.errors import ForbiddenError
from app.core.premium import ANALITICA_DIAS_GRATIS, BENEFICIOS, NO_INCLUIDO
from app.models.enums import EstadoSuscripcion, TemaInterfaz
from app.services import premium as premium_service
from tests.factories import crear_usuario, hacer_premium

# --- Quién es premium ---


def test_sin_suscripcion_no_es_premium(session, user):
    assert premium_service.es_premium(session, user) is False


def test_suscripcion_activa_es_premium(session, user):
    hacer_premium(session, user)
    assert premium_service.es_premium(session, user) is True


def test_suscripcion_caducada_no_es_premium(session, user):
    """El caso que justifica no guardar un booleano: la fila sigue diciendo ACTIVA y el
    periodo ya pasó. Nadie ha tocado nada y premium tiene que estar apagado."""
    hacer_premium(session, user, dias=-1)
    assert premium_service.es_premium(session, user) is False


def test_impagada_conserva_el_acceso_hasta_el_final_del_periodo(session, user):
    """Una tarjeta caducada no es una baja: Stripe reintenta y el acceso se conserva."""
    hacer_premium(session, user, estado=EstadoSuscripcion.IMPAGADA)
    assert premium_service.es_premium(session, user) is True


def test_cancelada_no_da_acceso_aunque_quede_periodo(session, user):
    hacer_premium(session, user, estado=EstadoSuscripcion.CANCELADA)
    assert premium_service.es_premium(session, user) is False


def test_cancelar_al_final_mantiene_el_acceso(session, user):
    """Quien cancela un día 3 conserva lo que ha pagado hasta el 30."""
    hacer_premium(session, user, cancelar_al_final=True)
    assert premium_service.es_premium(session, user) is True


def test_premium_ids_resuelve_la_lista_de_una_vez(session, user):
    otro = crear_usuario(session)
    tercero = crear_usuario(session)
    hacer_premium(session, user)
    hacer_premium(session, otro, dias=-3)

    ids = premium_service.premium_ids(session, [user.id, otro.id, tercero.id])

    assert ids == {user.id}


def test_premium_ids_con_lista_vacia_no_consulta(session):
    assert premium_service.premium_ids(session, []) == set()


# --- La analítica larga ---


def test_la_ventana_del_mes_es_de_todos(session, user):
    premium_service.ventana_permitida(session, user, ANALITICA_DIAS_GRATIS)


def test_la_ventana_larga_pide_premium(session, user):
    with pytest.raises(ForbiddenError) as exc:
        premium_service.ventana_permitida(session, user, 365)
    assert exc.value.code == "requiere_premium"


def test_la_ventana_larga_se_abre_con_premium(session, user):
    hacer_premium(session, user)
    premium_service.ventana_permitida(session, user, 365)


def test_analitica_larga_responde_403_sin_premium(auth_client):
    respuesta = auth_client.get("/api/v1/analitica?dias=365")
    assert respuesta.status_code == 403
    assert respuesta.json()["code"] == "requiere_premium"


def test_analitica_del_mes_responde_200_sin_premium(auth_client):
    assert auth_client.get("/api/v1/analitica?dias=30").status_code == 200


def test_la_exportacion_semanal_no_pide_premium(auth_client):
    """La portabilidad es un derecho del RGPD y no un extra: el CSV de semanas recorre el
    histórico entero y sigue siendo gratis (ADR-029)."""
    assert auth_client.get("/api/v1/export/semanas.csv").status_code == 200


# --- Temas ---


def test_el_tema_libre_no_pide_premium(session, user):
    premium_service.cambiar_tema(session, user, TemaInterfaz.KAIZU)
    assert user.tema is TemaInterfaz.KAIZU


def test_los_temas_de_color_piden_premium(session, user):
    with pytest.raises(ForbiddenError) as exc:
        premium_service.cambiar_tema(session, user, TemaInterfaz.INDIGO)
    assert exc.value.code == "requiere_premium"


def test_con_premium_se_cambia_el_tema(session, user):
    hacer_premium(session, user)
    premium_service.cambiar_tema(session, user, TemaInterfaz.CIRUELA)
    assert user.tema is TemaInterfaz.CIRUELA


def test_al_caducar_se_pinta_el_tema_libre_pero_no_se_pierde_la_eleccion(session, user):
    """Darse de baja no borra el gusto de nadie: la fila conserva el tema elegido y la
    interfaz vuelve al de siempre mientras no se pague."""
    suscripcion = hacer_premium(session, user)
    premium_service.cambiar_tema(session, user, TemaInterfaz.PIZARRA)

    suscripcion.periodo_fin = datetime.now(UTC) - timedelta(days=1)
    session.add(suscripcion)
    session.commit()

    assert user.tema is TemaInterfaz.PIZARRA
    assert premium_service.tema_efectivo(user, premium=False) is TemaInterfaz.KAIZU


def test_el_endpoint_del_tema_devuelve_el_perfil_actualizado(auth_client, session, user):
    hacer_premium(session, user)
    respuesta = auth_client.put("/api/v1/premium/tema", json={"tema": "indigo"})
    assert respuesta.status_code == 200
    assert respuesta.json()["tema"] == "indigo"
    assert respuesta.json()["premium"] is True


# --- La pantalla ---


def test_el_estado_lista_beneficios_y_lo_que_no_se_vende(auth_client):
    datos = auth_client.get("/api/v1/premium").json()

    assert datos["premium"] is False
    assert datos["suscripcion"] is None
    assert len(datos["beneficios"]) == len(BENEFICIOS)
    # Lo que no se vende viaja siempre: la promesa de que premium no compra ventaja de
    # juego solo sirve si se puede leer, también después de haber pagado (ADR-029).
    assert len(datos["no_incluido"]) == len(NO_INCLUIDO)
    assert datos["tema"] == "kaizu"


def test_el_estado_enseña_la_suscripcion_de_quien_la_tiene(auth_client, session, user):
    hacer_premium(session, user, cancelar_al_final=True)
    datos = auth_client.get("/api/v1/premium").json()

    assert datos["premium"] is True
    assert datos["suscripcion"]["plan"] == "mensual"
    assert datos["suscripcion"]["cancelar_al_final"] is True


def test_premium_no_toca_el_juego(session, user):
    """El contrato entero, en una línea: pagar no mueve ni un número del juego."""
    antes = (user.xp_total, user.nivel, user.hp_actual, user.racha_actual, user.escudos_racha)
    hacer_premium(session, user)
    session.refresh(user)
    assert (
        user.xp_total,
        user.nivel,
        user.hp_actual,
        user.racha_actual,
        user.escudos_racha,
    ) == antes


def test_el_distintivo_llega_al_perfil_propio(auth_client, session, user):
    hacer_premium(session, user)
    assert auth_client.get("/api/v1/users/me").json()["premium"] is True
