"""Modo sin evidencia obligatoria (PROJECT.md §7, Fase 4, tarea 6).

La tarea pedía **evaluar** si mantiene la integridad del sistema. La evaluación está en
ADR-028 y se resume en que sí, con tres condiciones, y estos tests son esas tres
condiciones:

1. **como mucho uno activo**, o el producto se convierte en una lista de tareas;
2. **cuenta igual** para el día: marcado sin prueba es cumplido.

Hasta ADR-046 había dos condiciones más, que se fueron con el juego: la mitad de XP, y
quedar fuera de los retos y de las insignias de evidencia.
"""

from app.core import game
from app.core.config import settings
from app.models.enums import EvidenceType
from tests.factories import crear_habito, crear_log, crear_usuario

API = settings.API_V1_PREFIX

SIN_EVIDENCIA = {
    "nombre": "Dejar de fumar",
    "criterio_exito": "Ni un cigarro en todo el día",
    "tipo_evidencia": "checkbox",
}


class TestLimite:
    def test_solo_uno_activo_sin_evidencia(self, auth_client):
        primera = auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA)
        assert primera.status_code == 201

        segunda = auth_client.post(
            f"{API}/habits", json={**SIN_EVIDENCIA, "nombre": "Otro sin prueba"}
        )

        assert segunda.status_code == 409
        assert segunda.json()["code"] == "limite_sin_evidencia"

    def test_el_resumen_lo_cuenta(self, auth_client):
        auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA)

        resumen = auth_client.get(f"{API}/habits/resumen").json()

        assert resumen["sin_evidencia"] == 1
        assert resumen["max_sin_evidencia"] == game.MAX_ACTIVE_SIN_EVIDENCIA

    def test_desactivarlo_libera_la_plaza(self, auth_client, session, user):
        from app.models.habit import Habit

        creado = auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA).json()
        fila = session.get(Habit, creado["id"])
        fila.activo = False
        session.add(fila)
        session.commit()

        otro = auth_client.post(f"{API}/habits", json={**SIN_EVIDENCIA, "nombre": "El siguiente"})

        assert otro.status_code == 201

    def test_editar_un_activo_no_se_salta_el_límite(self, auth_client):
        """Crear y activar lo comprobaban; editar no, y la lista entera podía quedarse
        sin demostrar nada pasando los hábitos a «sin evidencia» uno a uno."""
        auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA)
        con_foto = auth_client.post(
            f"{API}/habits",
            json={
                "nombre": "Salir a correr",
                "criterio_exito": "30 minutos corriendo",
                "tipo_evidencia": "foto",
            },
        ).json()

        editado = auth_client.patch(
            f"{API}/habits/{con_foto['id']}", json={"tipo_evidencia": "checkbox"}
        )

        assert editado.status_code == 409
        assert editado.json()["code"] == "limite_sin_evidencia"
        assert auth_client.get(f"{API}/habits/resumen").json()["sin_evidencia"] == 1

    def test_editar_el_que_ya_es_sin_evidencia_sigue_permitido(self, auth_client):
        creado = auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA).json()

        editado = auth_client.patch(
            f"{API}/habits/{creado['id']}",
            json={"nombre": "Sin picar entre horas", "tipo_evidencia": "checkbox"},
        )

        assert editado.status_code == 200

    def test_el_primero_sin_evidencia_se_puede_hacer_editando(self, auth_client):
        con_foto = auth_client.post(
            f"{API}/habits",
            json={
                "nombre": "Salir a correr",
                "criterio_exito": "30 minutos corriendo",
                "tipo_evidencia": "foto",
            },
        ).json()

        editado = auth_client.patch(
            f"{API}/habits/{con_foto['id']}", json={"tipo_evidencia": "checkbox"}
        )

        assert editado.status_code == 200

    def test_los_demas_habitos_no_se_ven_afectados(self, auth_client):
        auth_client.post(f"{API}/habits", json=SIN_EVIDENCIA)

        con_foto = auth_client.post(
            f"{API}/habits",
            json={
                "nombre": "Salir a correr",
                "criterio_exito": "30 minutos corriendo",
                "tipo_evidencia": "foto",
            },
        )

        assert con_foto.status_code == 201


class TestRegistro:
    def test_el_dia_cuenta_igual(self, session, user):
        """Marcado sin prueba, pero cumplido: el día no distingue."""
        habito = crear_habito(session, user, tipo_evidencia=EvidenceType.CHECKBOX, activo=True)
        log = crear_log(session, user, habito)

        assert log.cuenta_como_cumplido is True


def test_el_catalogo_nunca_ofrece_hábitos_sin_evidencia(session):
    """La válvula es para hábitos propios. Lo que la aplicación recomienda se demuestra."""
    from app.db.seed import CATALOGO

    assert all(entrada[5] is not EvidenceType.CHECKBOX for entrada in CATALOGO)


def test_otra_persona_tambien_puede_tener_el_suyo(session, user):
    """El límite es por persona, no global."""
    otra = crear_usuario(session)
    crear_habito(session, user, tipo_evidencia=EvidenceType.CHECKBOX, activo=True)
    crear_habito(session, otra, tipo_evidencia=EvidenceType.CHECKBOX, activo=True)

    from app.services import habits as habits_service

    assert habits_service.contar_activos_sin_evidencia(session, otra) == 1
