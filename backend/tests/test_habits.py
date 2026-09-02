"""Catálogo, CRUD de hábitos y reglas de la lista activa.

Las reglas que se prueban aquí son las que impiden farmear el sistema (DECISIONS.md §2.4):
el máximo de activos, el cooldown de 7 días y que los cambios no afecten al día en curso.
Todas se prueban a través de la API, porque es donde el usuario las va a intentar saltar.
"""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core import game
from app.core.config import settings
from app.core.time import local_today, local_tomorrow
from app.db.seed import sembrar
from app.models.enums import Difficulty, EvidenceType
from app.models.habit import DIAS_LABORABLES, FIN_DE_SEMANA, TODOS_LOS_DIAS, Habit
from tests.factories import crear_habito, crear_usuario

API = settings.API_V1_PREFIX

HABITO_CUSTOM = {
    "nombre": "Tocar la guitarra",
    "criterio_exito": "30 minutos de práctica con metrónomo",
    "tipo_evidencia": "video",
    "dificultad": "medio",
}


@pytest.fixture(name="catalogo")
def catalogo_fixture(session):
    sembrar(session)
    return session


def _crear(auth_client, **overrides) -> dict:
    datos = {**HABITO_CUSTOM, **overrides}
    respuesta = auth_client.post(f"{API}/habits", json=datos)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


# --- Catálogo ---


def test_el_catalogo_llega_con_habitos_de_todas_las_categorias(auth_client, catalogo):
    respuesta = auth_client.get(f"{API}/habit-templates")
    assert respuesta.status_code == 200
    plantillas = respuesta.json()
    assert len(plantillas) >= 20
    categorias = {p["categoria"] for p in plantillas}
    # PROJECT.md pide biblioteca de salud, social, lectura, pantalla, meta personal,
    # sueño y alimentación: si una categoría se queda sin hábitos, el onboarding enseña
    # una pestaña vacía.
    assert {
        "salud",
        "social",
        "lectura",
        "pantalla",
        "meta_personal",
        "sueno",
        "alimentacion",
    } <= categorias


def test_el_catalogo_se_filtra_por_categoria(auth_client, catalogo):
    respuesta = auth_client.get(f"{API}/habit-templates", params={"categoria": "lectura"})
    assert {p["categoria"] for p in respuesta.json()} == {"lectura"}


def test_todo_el_catalogo_exige_evidencia_demostrable(auth_client, catalogo):
    """Principio 2 de PROJECT.md: evidencia sobre intención. Nada de checkboxes."""
    tipos = {p["tipo_evidencia"] for p in auth_client.get(f"{API}/habit-templates").json()}
    assert "checkbox" not in tipos


def test_el_catalogo_necesita_sesion(client):
    assert client.get(f"{API}/habit-templates").status_code == 401


def test_sembrar_dos_veces_no_duplica(session):
    creados, _ = sembrar(session)
    de_nuevo, actualizados = sembrar(session)
    assert de_nuevo == 0
    assert actualizados == creados


# --- Creación ---


def test_crear_habito_custom_lo_deja_activo_desde_manana(auth_client, user):
    habito = _crear(auth_client)

    assert habito["activo"] is True
    # Nunca desde hoy: activar un hábito a las 23:00 no puede contar para el día en curso.
    assert habito["activo_desde"] == local_tomorrow(user.timezone).isoformat()
    assert habito["activo_desde"] > local_today(user.timezone).isoformat()


def test_crear_habito_sin_activar_no_ocupa_plaza(auth_client):
    habito = _crear(auth_client, activar=False)
    assert habito["activo"] is False
    assert auth_client.get(f"{API}/habits/resumen").json()["activos"] == 0


def test_crear_desde_plantilla_hereda_lo_no_indicado(auth_client, catalogo):
    plantilla = auth_client.get(f"{API}/habit-templates", params={"categoria": "lectura"}).json()[0]

    respuesta = auth_client.post(
        f"{API}/habits/desde-plantilla", json={"template_id": plantilla["id"]}
    )

    assert respuesta.status_code == 201
    habito = respuesta.json()
    assert habito["nombre"] == plantilla["nombre"]
    assert habito["criterio_exito"] == plantilla["criterio_exito"]
    assert habito["tipo_evidencia"] == plantilla["tipo_evidencia"]
    assert habito["template_id"] == plantilla["id"]


def test_crear_desde_plantilla_admite_personalizar(auth_client, catalogo):
    plantilla = auth_client.get(f"{API}/habit-templates", params={"categoria": "lectura"}).json()[0]

    habito = auth_client.post(
        f"{API}/habits/desde-plantilla",
        json={
            "template_id": plantilla["id"],
            "nombre": "Leer antes de dormir",
            "dificultad": "dificil",
        },
    ).json()

    assert habito["nombre"] == "Leer antes de dormir"
    assert habito["dificultad"] == "dificil"
    assert habito["template_id"] == plantilla["id"]


def test_crear_desde_una_plantilla_inexistente_da_404(auth_client, catalogo):
    respuesta = auth_client.post(f"{API}/habits/desde-plantilla", json={"template_id": 9999})
    assert respuesta.status_code == 404


def test_habito_personalizado_necesita_dias_programados(auth_client):
    respuesta = auth_client.post(
        f"{API}/habits", json={**HABITO_CUSTOM, "frecuencia": "personalizado"}
    )
    assert respuesta.status_code == 422


def test_habito_personalizado_guarda_sus_dias(auth_client):
    habito = _crear(auth_client, frecuencia="personalizado", dias_programados=[0, 2, 4])
    assert habito["dias_programados"] == [0, 2, 4]


def test_metrica_incompleta_se_rechaza(auth_client):
    """Sin unidad no hay nada que mostrar en la boleta de 30 días de Fase 2."""
    respuesta = auth_client.post(
        f"{API}/habits", json={**HABITO_CUSTOM, "metrica_nombre": "Duración"}
    )
    assert respuesta.status_code == 422


# --- Límite de hábitos activos ---


def test_no_se_pueden_pasar_del_maximo_de_activos(auth_client):
    for n in range(game.MAX_ACTIVE_HABITS):
        _crear(auth_client, nombre=f"Hábito número {n}")

    respuesta = auth_client.post(f"{API}/habits", json={**HABITO_CUSTOM, "nombre": "Uno de más"})

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "limite_activos"


def test_al_rechazar_por_limite_no_queda_el_habito_creado(auth_client):
    for n in range(game.MAX_ACTIVE_HABITS):
        _crear(auth_client, nombre=f"Hábito número {n}")

    auth_client.post(f"{API}/habits", json={**HABITO_CUSTOM, "nombre": "Uno de más"})

    nombres = [h["nombre"] for h in auth_client.get(f"{API}/habits").json()]
    assert "Uno de más" not in nombres


def test_el_resumen_guia_el_onboarding(auth_client):
    vacio = auth_client.get(f"{API}/habits/resumen").json()
    assert vacio == {
        "activos": 0,
        "minimo": game.MIN_ACTIVE_HABITS,
        "maximo": game.MAX_ACTIVE_HABITS,
        "puede_activar_mas": True,
        "cumple_minimo": False,
        "sin_evidencia": 0,
        "max_sin_evidencia": game.MAX_ACTIVE_SIN_EVIDENCIA,
    }

    for n in range(game.MIN_ACTIVE_HABITS):
        _crear(auth_client, nombre=f"Hábito número {n}")

    assert auth_client.get(f"{API}/habits/resumen").json()["cumple_minimo"] is True


# --- Cooldown ---


def test_no_se_puede_desactivar_un_habito_recien_activado(auth_client):
    habito = _crear(auth_client)

    respuesta = auth_client.post(f"{API}/habits/{habito['id']}/desactivar")

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "cooldown_activo"


def test_pasado_el_cooldown_se_puede_desactivar(auth_client, session, user):
    habito = _crear(auth_client)
    fila = session.get(Habit, habito["id"])
    fila.cambio_activacion_en = datetime.now(UTC) - timedelta(
        days=game.HABIT_CHANGE_COOLDOWN_DAYS, seconds=1
    )
    session.add(fila)
    session.commit()

    respuesta = auth_client.post(f"{API}/habits/{habito['id']}/desactivar")

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["activo"] is False
    # La baja también empieza mañana: el hábito sigue contando hoy.
    assert cuerpo["inactivo_desde"] == local_tomorrow(user.timezone).isoformat()


def test_la_respuesta_dice_cuando_acaba_el_cooldown(auth_client):
    """Para que la interfaz deshabilite el botón, en lugar de sorprender con un 409."""
    habito = _crear(auth_client)
    assert habito["cooldown_hasta"] is not None

    esperado = datetime.fromisoformat(habito["cooldown_hasta"])
    assert esperado - datetime.now(UTC) <= timedelta(days=game.HABIT_CHANGE_COOLDOWN_DAYS)


def test_archivar_no_es_la_puerta_trasera_del_cooldown(auth_client):
    """Si archivar valiese con el hábito activo, sortearía el cooldown de un plumazo."""
    habito = _crear(auth_client)

    respuesta = auth_client.post(f"{API}/habits/{habito['id']}/archivar")

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "archivar_habito_activo"


def test_el_cooldown_no_impide_crear_un_habito_nuevo(auth_client):
    """El cooldown es por hábito, no por usuario: crear no bloquea, cambiar sí."""
    _crear(auth_client, nombre="Primer hábito")
    segundo = auth_client.post(f"{API}/habits", json={**HABITO_CUSTOM, "nombre": "Segundo hábito"})
    assert segundo.status_code == 201


def test_activar_un_habito_que_ya_esta_activo_falla(auth_client):
    habito = _crear(auth_client)
    respuesta = auth_client.post(f"{API}/habits/{habito['id']}/activar")
    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "ya_activo"


def test_activar_un_habito_nunca_activado_no_tiene_cooldown(auth_client):
    habito = _crear(auth_client, activar=False)
    assert habito["cooldown_hasta"] is None

    respuesta = auth_client.post(f"{API}/habits/{habito['id']}/activar")
    assert respuesta.status_code == 200


# --- Edición y archivado ---


def test_editar_un_habito_no_toca_su_estado_de_activacion(auth_client):
    habito = _crear(auth_client)

    respuesta = auth_client.patch(
        f"{API}/habits/{habito['id']}", json={"nombre": "Guitarra por la mañana"}
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["nombre"] == "Guitarra por la mañana"
    assert respuesta.json()["activo"] is True
    assert respuesta.json()["activo_desde"] == habito["activo_desde"]


def test_archivar_un_habito_inactivo_lo_saca_del_listado(auth_client):
    habito = _crear(auth_client, activar=False)

    assert auth_client.post(f"{API}/habits/{habito['id']}/archivar").status_code == 200

    assert auth_client.get(f"{API}/habits").json() == []
    archivados = auth_client.get(f"{API}/habits", params={"incluir_archivados": True}).json()
    assert len(archivados) == 1
    assert archivados[0]["archivado"] is True


def test_un_habito_archivado_no_se_edita(auth_client):
    habito = _crear(auth_client, activar=False)
    auth_client.post(f"{API}/habits/{habito['id']}/archivar")

    respuesta = auth_client.patch(f"{API}/habits/{habito['id']}", json={"nombre": "Otro nombre"})
    assert respuesta.status_code == 409


def test_desarchivar_lo_devuelve_al_listado(auth_client):
    habito = _crear(auth_client, activar=False)
    auth_client.post(f"{API}/habits/{habito['id']}/archivar")

    assert auth_client.post(f"{API}/habits/{habito['id']}/desarchivar").status_code == 200
    assert len(auth_client.get(f"{API}/habits").json()) == 1


# --- Aislamiento entre usuarios ---


def test_no_se_ven_ni_se_tocan_los_habitos_de_otro(auth_client, session):
    otra_persona = crear_usuario(session)
    ajeno = crear_habito(session, otra_persona)

    assert auth_client.get(f"{API}/habits").json() == []
    # 404 y no 403: un 403 confirmaría que ese id existe y es de alguien.
    assert auth_client.get(f"{API}/habits/{ajeno.id}").status_code == 404
    assert auth_client.patch(f"{API}/habits/{ajeno.id}", json={"nombre": "Mío"}).status_code == 404
    assert auth_client.post(f"{API}/habits/{ajeno.id}/activar").status_code == 404


# --- Días programados: lo que consumirá el cierre de día de Fase 2 ---


@pytest.mark.parametrize(
    ("mascara", "dia", "esperado"),
    [
        (TODOS_LOS_DIAS, date(2026, 8, 24), True),  # lunes
        (TODOS_LOS_DIAS, date(2026, 8, 30), True),  # domingo
        (DIAS_LABORABLES, date(2026, 8, 28), True),  # viernes
        (DIAS_LABORABLES, date(2026, 8, 29), False),  # sábado
        (FIN_DE_SEMANA, date(2026, 8, 30), True),  # domingo
        (FIN_DE_SEMANA, date(2026, 8, 26), False),  # miércoles
    ],
)
def test_cuenta_el_dia_respeta_los_dias_programados(session, user, mascara, dia, esperado):
    habito = crear_habito(
        session, user, activo=True, activo_desde=date(2026, 1, 1), dias_programados=mascara
    )
    assert habito.cuenta_el_dia(dia) is esperado


def test_cuenta_el_dia_ignora_los_dias_anteriores_al_alta(session, user):
    habito = crear_habito(session, user, activo=True, activo_desde=date(2026, 8, 25))
    assert habito.cuenta_el_dia(date(2026, 8, 24)) is False
    assert habito.cuenta_el_dia(date(2026, 8, 25)) is True


def test_cuenta_el_dia_deja_de_contar_desde_la_baja(session, user):
    habito = crear_habito(
        session,
        user,
        activo=False,
        activo_desde=date(2026, 8, 1),
        inactivo_desde=date(2026, 8, 26),
    )
    assert habito.cuenta_el_dia(date(2026, 8, 25)) is True
    assert habito.cuenta_el_dia(date(2026, 8, 26)) is False


def test_un_habito_sin_activar_nunca_cuenta(session, user):
    habito = crear_habito(session, user)
    assert habito.cuenta_el_dia(date(2026, 8, 26)) is False


# --- Zona horaria del usuario ---


def test_la_fecha_de_efecto_usa_la_zona_del_usuario(client, session):
    """Dos personas activan un hábito a la vez y su "mañana" puede no ser el mismo día."""
    tokio = crear_usuario(session, timezone="Asia/Tokyo")
    from app.core.security import create_token

    client.headers["Authorization"] = f"Bearer {create_token(str(tokio.id), 'access')}"
    habito = client.post(f"{API}/habits", json=HABITO_CUSTOM).json()

    assert habito["activo_desde"] == local_tomorrow("Asia/Tokyo").isoformat()


def test_el_tipo_de_evidencia_y_la_dificultad_se_guardan_como_enum(session, user):
    habito = crear_habito(session, user)
    session.expire_all()
    recargado = session.get(Habit, habito.id)
    # No como cadenas sueltas: el código compara `is` contra el miembro del enum.
    assert recargado.tipo_evidencia is EvidenceType.FOTO
    assert recargado.dificultad is Difficulty.FACIL
