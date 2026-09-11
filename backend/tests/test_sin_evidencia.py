"""Modo sin evidencia obligatoria (PROJECT.md §7, Fase 4, tarea 6).

La tarea pedía **evaluar** si mantiene la integridad del sistema. La evaluación está en
ADR-028 y se resume en que sí, con tres condiciones, y estos tests son esas tres
condiciones:

1. **como mucho uno activo**, o el producto se convierte en una lista de tareas;
2. **la mitad de XP**, porque lo que se recompensa es demostrar el hábito;
3. **fuera de donde afecta a otros**: ni retos, ni jurado, ni insignias de evidencia.

El HP y la racha **no** cambian: fallar duele lo mismo se demuestre o no. Penalizar dos
veces la misma elección convertiría la válvula en una trampa.
"""

from app.core import game, scoring
from app.core.config import settings
from app.models.enums import Difficulty, EvidenceType, ModerationFlag
from app.services import logros as logros_service
from tests.factories import crear_habito, crear_log, crear_usuario

API = settings.API_V1_PREFIX

SIN_EVIDENCIA = {
    "nombre": "Dejar de fumar",
    "criterio_exito": "Ni un cigarro en todo el día",
    "tipo_evidencia": "checkbox",
    "dificultad": "medio",
}


class TestXP:
    def test_sin_evidencia_vale_la_mitad(self):
        demostrado = scoring.xp_por_habito(Difficulty.MEDIO, 0)
        marcado = scoring.xp_por_habito(Difficulty.MEDIO, 0, sin_evidencia=True)

        assert marcado == round(demostrado * float(game.XP_RATIO_SIN_EVIDENCIA))

    def test_la_dificultad_y_la_racha_siguen_contando(self):
        """La rebaja es una proporción, no un XP fijo: un hábito difícil con racha larga
        sigue valiendo más que uno fácil recién empezado."""
        dificil = scoring.xp_por_habito(Difficulty.DIFICIL, 21, sin_evidencia=True)
        facil = scoring.xp_por_habito(Difficulty.FACIL, 0, sin_evidencia=True)

        assert dificil > facil

    def test_el_dia_cierra_igual_con_prueba_y_sin_ella(self, session, user):
        """La rebaja es solo de XP. Un día con dos hábitos cumplidos cierra igual aunque
        uno de ellos se haya marcado sin prueba: el HP y la racha no distinguen, y
        penalizar dos veces la misma elección convertiría la válvula en una trampa."""
        from datetime import timedelta

        from app.core.time import local_today
        from app.services import dayclose

        otra = crear_usuario(session)
        ayer = local_today(user.timezone) - timedelta(days=1)

        for persona, tipos in (
            (user, (EvidenceType.FOTO, EvidenceType.FOTO)),
            (otra, (EvidenceType.FOTO, EvidenceType.CHECKBOX)),
        ):
            for n, tipo in enumerate(tipos):
                habito = crear_habito(
                    session,
                    persona,
                    nombre=f"Hábito {n}",
                    tipo_evidencia=tipo,
                    activo=True,
                    activo_desde=ayer,
                )
                crear_log(session, persona, habito, fecha_local=ayer)

        con_prueba = dayclose.cerrar_dia(session, user, ayer)
        sin_prueba = dayclose.cerrar_dia(session, otra, ayer)

        assert con_prueba.delta_hp == sin_prueba.delta_hp
        assert con_prueba.racha_resultante == sin_prueba.racha_resultante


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


class TestDondeNoEntra:
    def test_no_se_puede_retar_con_un_habito_sin_evidencia(self, auth_client, session, user):
        """El reto compara días cumplidos entre dos personas: una casilla que nadie puede
        contrastar lo convertiría en un concurso de pulsar un botón."""
        habito = crear_habito(session, user, tipo_evidencia=EvidenceType.CHECKBOX, activo=True)

        respuesta = auth_client.post(
            f"{API}/retos",
            json={"titulo": "A ver quién aguanta", "habito_id": habito.id, "dias": 7},
        )

        assert respuesta.status_code == 409
        assert respuesta.json()["code"] == "habito_sin_evidencia"

    def test_no_va_al_jurado_del_clan(self, session, user, monkeypatch):
        """Pedirle a cinco personas que voten sobre una casilla marcada gasta la única
        atención que el jurado tiene."""
        from app.services import logs as logs_service

        monkeypatch.setattr(logs_service, "_hay_jurado", lambda session, user: True)  # noqa: ARG005
        habito = crear_habito(
            session, user, tipo_evidencia=EvidenceType.CHECKBOX, activo=True, activo_desde=None
        )
        habito.activo_desde = logs_service.local_today(user.timezone)
        session.add(habito)
        session.commit()

        log = logs_service.registrar(session, user, habito)

        assert log.motivo_revision is ModerationFlag.NINGUNA

    def test_no_cuenta_para_las_insignias_de_evidencia(self, session, user):
        con_prueba = crear_habito(session, user, nombre="Correr", activo=True)
        sin_prueba = crear_habito(
            session, user, nombre="No fumar", tipo_evidencia=EvidenceType.CHECKBOX, activo=True
        )
        crear_log(session, user, con_prueba)
        crear_log(session, user, sin_prueba)

        assert logros_service.metricas(session, user)["evidencias"] == 1


class TestRegistro:
    def test_marcar_el_habito_da_la_mitad_de_xp(self, session, user):
        from app.services import logs as logs_service

        habito = crear_habito(
            session,
            user,
            tipo_evidencia=EvidenceType.CHECKBOX,
            dificultad=Difficulty.MEDIO,
            activo=True,
        )
        habito.activo_desde = logs_service.local_today(user.timezone)
        session.add(habito)
        session.commit()

        log = logs_service.registrar(session, user, habito)

        assert log.xp_otorgado == scoring.xp_por_habito(Difficulty.MEDIO, 0, sin_evidencia=True)

    def test_el_dia_cuenta_igual(self, session, user):
        """Marcado sin prueba, pero cumplido: el HP y la racha no distinguen."""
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
