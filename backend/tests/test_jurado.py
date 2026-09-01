"""Validación por pares (PROJECT.md §7, Fase 3, tarea 2).

Es la pieza que toca el estado del que cuelgan XP, HP y racha, así que lo que se prueba
aquí no es solo que el voto funcione, sino que **el resto del juego no cambia mientras
nadie vota**: la evidencia pendiente sigue contando como cumplida, el XP se otorga al
subir y el día se cierra igual. Un jurado que castigue por adelantado a quien espera el
voto de sus compañeros sería peor que no tener jurado.
"""

from datetime import timedelta

import pytest

from app.core import game
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.time import local_today
from app.db.types import utcnow
from app.models.enums import EvidenceType, LogStatus, ModerationFlag, VotoJurado
from app.services import clanes as clanes_service
from app.services import jurado as jurado_service
from app.services import logs as logs_service
from app.services import moderation as moderation_service
from tests.factories import crear_clan, crear_habito, crear_log, crear_usuario, meter_en_clan


@pytest.fixture(name="clan_con_jurado")
def clan_con_jurado_fixture(session, user):
    """Un clan de tres —el mínimo para que el jurado sea un jurado— ya validando."""
    clan = crear_clan(session, user)
    for _ in range(2):
        meter_en_clan(session, clan, crear_usuario(session))
    jurado_service.activar(session, user, True)
    return clan


def _habito_de_texto(session, user):
    """Un hábito de texto activo desde ayer: la evidencia de texto no toca el bucket y
    deja el test centrado en el veredicto y no en la subida."""
    return crear_habito(
        session,
        user,
        tipo_evidencia=EvidenceType.TEXTO,
        activo=True,
        activo_desde=local_today(user.timezone) - timedelta(days=1),
    )


def _miembros(session, clan, excepto):
    return [u for u in clanes_service.usuarios_del_clan(session, clan) if u.id != excepto.id]


class TestInterruptor:
    def test_nace_apagado(self, session, user):
        """La autoaprobación es el camino que ya funciona: el jurado se enciende a mano."""
        clan = crear_clan(session, user)
        assert clan.jurado_activo is False
        assert jurado_service.jurado_activo_para(session, user) is None

    def test_un_clan_pequeno_no_puede_encenderlo(self, session, user):
        """Con dos personas el jurado es una sola, que es lo que el umbral de dos votos
        quiere evitar."""
        crear_clan(session, user)
        with pytest.raises(ConflictError) as error:
            jurado_service.activar(session, user, True)
        assert error.value.code == "clan_pequeno"

    def test_solo_el_lider_lo_enciende(self, session, user):
        clan = crear_clan(session, user)
        otro = crear_usuario(session)
        meter_en_clan(session, clan, otro)
        meter_en_clan(session, clan, crear_usuario(session))

        with pytest.raises(ForbiddenError) as error:
            jurado_service.activar(session, otro, True)
        assert error.value.code == "no_es_lider"

    def test_si_el_clan_encoge_deja_de_juzgar(self, session, user, clan_con_jurado):
        """El interruptor sigue encendido, pero por debajo de la masa crítica no juzga:
        apagarlo automáticamente obligaría al líder a volver a encenderlo sin saber por qué
        se apagó."""
        otros = _miembros(session, clan_con_jurado, user)
        clanes_service.salir(session, otros[0])

        assert jurado_service.jurado_activo_para(session, user) is None


class TestFlujo:
    def test_la_evidencia_entra_en_manos_del_clan(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        assert log.estado is LogStatus.EN_REVISION
        assert log.motivo_revision is ModerationFlag.JURADO

    def test_el_xp_se_otorga_al_subir_y_no_al_validar(self, session, user, clan_con_jurado):
        """Si dependiera del voto, el marcador de una persona dependería de a qué hora
        abren la app sus compañeros, y el cierre de día encontraría sin recompensa un
        trabajo ya hecho."""
        habito = _habito_de_texto(session, user)
        xp_antes = user.xp_total

        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        session.refresh(user)

        assert log.xp_otorgado > 0
        assert user.xp_total == xp_antes + log.xp_otorgado

    def test_lo_pendiente_cuenta_como_cumplido(self, session, user, clan_con_jurado):
        """Mientras el clan no vote, el día se cierra como si estuviera aprobada: castigar
        por adelantado a quien espera el voto ajeno sería el peor de los mundos."""
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        assert log.cuenta_como_cumplido is True

    def test_no_aparece_en_la_cola_de_los_administradores(self, session, user, clan_con_jurado):
        """Dos colas con dos propósitos: la de moderación protege a la plataforma de
        contenido que no debería existir, y el volumen del jurado la ahogaría."""
        habito = _habito_de_texto(session, user)
        logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        assert moderation_service.cola(session) == []
        assert moderation_service.contar_pendientes(session) == 0

    def test_sin_jurado_la_evidencia_se_autoaprueba(self, session, user):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, crear_usuario(session))
        habito = _habito_de_texto(session, user)

        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        assert log.estado is LogStatus.APROBADO


class TestVoto:
    def test_dos_votos_a_favor_la_aprueban(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        jueces = _miembros(session, clan_con_jurado, user)

        jurado_service.votar(session, jueces[0], log, VotoJurado.VALIDA)
        assert log.estado is LogStatus.EN_REVISION  # uno solo no decide

        jurado_service.votar(session, jueces[1], log, VotoJurado.VALIDA)
        session.refresh(log)
        assert log.estado is LogStatus.APROBADO
        assert log.motivo_revision is ModerationFlag.NINGUNA

    def test_dos_votos_en_contra_la_rechazan_y_revierten_el_xp(
        self, session, user, clan_con_jurado
    ):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        session.refresh(user)
        xp_con_evidencia = user.xp_total
        jueces = _miembros(session, clan_con_jurado, user)

        jurado_service.votar(session, jueces[0], log, VotoJurado.NO_VALIDA, "No se ve el libro")
        jurado_service.votar(session, jueces[1], log, VotoJurado.NO_VALIDA, "Es la foto de ayer")

        session.refresh(log)
        session.refresh(user)
        assert log.estado is LogStatus.RECHAZADO
        assert log.xp_otorgado == 0
        assert user.xp_total < xp_con_evidencia

    def test_el_rechazo_no_baja_de_nivel(self, session, user, clan_con_jurado):
        """Misma razón que en moderación: quitar un nivel que la persona vio ganar
        convierte un veredicto en una razón para desinstalar."""
        user.nivel = 4
        user.xp_total = 500
        session.add(user)
        session.commit()

        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        session.refresh(user)
        # El nivel se mide *después* de registrar: la evidencia pudo hacerle subir, y lo
        # que se comprueba es que el veredicto no lo deshace.
        nivel_antes = user.nivel

        jueces = _miembros(session, clan_con_jurado, user)
        jurado_service.votar(session, jueces[0], log, VotoJurado.NO_VALIDA, "No vale")
        jurado_service.votar(session, jueces[1], log, VotoJurado.NO_VALIDA, "No vale")

        session.refresh(user)
        assert user.nivel == nivel_antes

    def test_rechazar_exige_decir_por_que(self, session, user, clan_con_jurado):
        """Rechazar el trabajo de alguien sin explicación es la forma más rápida de que el
        jurado se sienta un castigo."""
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        juez = _miembros(session, clan_con_jurado, user)[0]

        with pytest.raises(ConflictError) as error:
            jurado_service.votar(session, juez, log, VotoJurado.NO_VALIDA)
        assert error.value.code == "motivo_obligatorio"

    def test_el_motivo_llega_al_autor_sin_decir_quien_lo_escribio(
        self, session, user, clan_con_jurado
    ):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        jueces = _miembros(session, clan_con_jurado, user)

        jurado_service.votar(session, jueces[0], log, VotoJurado.NO_VALIDA, "No se ve el libro")
        jurado_service.votar(session, jueces[1], log, VotoJurado.NO_VALIDA, "Es de ayer")

        session.refresh(log)
        assert "No se ve el libro" in log.nota_moderacion
        for juez in jueces:
            assert juez.username not in log.nota_moderacion

    def test_nadie_vota_su_propia_evidencia(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        with pytest.raises(ForbiddenError) as error:
            jurado_service.votar(session, user, log, VotoJurado.VALIDA)
        assert error.value.code == "voto_propio"

    def test_no_se_vota_dos_veces(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        juez = _miembros(session, clan_con_jurado, user)[0]

        jurado_service.votar(session, juez, log, VotoJurado.VALIDA)
        with pytest.raises(ConflictError) as error:
            jurado_service.votar(session, juez, log, VotoJurado.VALIDA)
        assert error.value.code == "voto_repetido"

    def test_alguien_de_fuera_no_vota(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        extrano = crear_usuario(session)

        with pytest.raises((ForbiddenError, NotFoundError)):
            jurado_service.votar(session, extrano, log, VotoJurado.VALIDA)

    def test_una_evidencia_resuelta_ya_no_admite_votos(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")
        clan = clan_con_jurado
        meter_en_clan(session, clan, (tercero := crear_usuario(session)))
        jueces = _miembros(session, clan, user)

        jurado_service.votar(session, jueces[0], log, VotoJurado.VALIDA)
        jurado_service.votar(session, jueces[1], log, VotoJurado.VALIDA)

        with pytest.raises(ConflictError) as error:
            jurado_service.votar(session, tercero, log, VotoJurado.VALIDA)
        assert error.value.code == "ya_resuelta"


class TestCola:
    def test_la_cola_trae_la_evidencia_de_los_demas(self, session, user, clan_con_jurado):
        otro = _miembros(session, clan_con_jurado, user)[0]
        habito = _habito_de_texto(session, otro)
        log = logs_service.registrar(session, otro, habito, texto="He salido a correr hoy")

        pendientes = jurado_service.pendientes(session, user)
        assert [p.id for p in pendientes] == [log.id]

    def test_la_propia_no_esta_en_la_cola(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        assert jurado_service.pendientes(session, user) == []

    def test_lo_ya_votado_desaparece_de_la_cola(self, session, user, clan_con_jurado):
        otro = _miembros(session, clan_con_jurado, user)[0]
        habito = _habito_de_texto(session, otro)
        log = logs_service.registrar(session, otro, habito, texto="He salido a correr hoy")

        jurado_service.votar(session, user, log, VotoJurado.VALIDA)
        assert jurado_service.pendientes(session, user) == []


class TestCaducidad:
    def test_el_silencio_del_clan_no_es_un_veredicto(self, session, user, clan_con_jurado):
        """A las 48 horas se aprueba sola: castigar a alguien por la inactividad de sus
        compañeros es lo único del sistema sobre lo que no tiene ningún control."""
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        log.registrado_en = utcnow() - timedelta(hours=game.JURY_AUTO_APPROVE_HOURS + 1)
        session.add(log)
        session.commit()

        assert jurado_service.resolver_caducadas(session) == 1
        session.refresh(log)
        assert log.estado is LogStatus.APROBADO
        assert log.xp_otorgado > 0

    def test_lo_reciente_sigue_esperando(self, session, user, clan_con_jurado):
        habito = _habito_de_texto(session, user)
        log = logs_service.registrar(session, user, habito, texto="He leído treinta páginas")

        assert jurado_service.resolver_caducadas(session) == 0
        session.refresh(log)
        assert log.estado is LogStatus.EN_REVISION


class TestApi:
    def test_sin_clan_la_cola_viene_vacia_y_apagada(self, auth_client):
        respuesta = auth_client.get("/api/v1/jurado")
        assert respuesta.status_code == 200
        assert respuesta.json() == {"activo": False, "pendientes": 0, "items": []}

    def test_votar_evidencia_ajena_al_clan_es_un_404(self, session, auth_client, user):
        extrano = crear_usuario(session)
        habito = crear_habito(session, extrano, activo=True)
        log = crear_log(session, extrano, habito)

        respuesta = auth_client.post(f"/api/v1/jurado/{log.id}/voto", json={"voto": "valida"})
        assert respuesta.status_code == 404

    def test_la_cola_no_revela_el_recuento_parcial(self, session, auth_client, user):
        """Enseñar "ya lleva un voto a favor" convierte el segundo voto en un trámite."""
        clan = crear_clan(session, user)
        otro = crear_usuario(session)
        meter_en_clan(session, clan, otro)
        meter_en_clan(session, clan, crear_usuario(session))
        jurado_service.activar(session, user, True)

        habito = _habito_de_texto(session, otro)
        logs_service.registrar(session, otro, habito, texto="He salido a correr hoy")

        item = auth_client.get("/api/v1/jurado").json()["items"][0]
        assert "votos" not in item
        assert "recuento" not in item
        assert item["autor"]["username"] == otro.username
