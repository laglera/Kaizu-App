"""Reportes, cola de revisión y acciones de administración (DECISIONS.md §6.3)."""

import pytest

from app.core.errors import ConflictError, ForbiddenError
from app.core.media import distancia_hamming, phash
from app.core.time import local_today
from app.models.enums import LogStatus, ModerationFlag, ReportReason, ReportStatus
from app.services import moderation as moderation_service
from tests.factories import crear_habito, crear_log, crear_usuario, emparejar


@pytest.fixture(name="otro")
def otro_fixture(session):
    return crear_usuario(session)


@pytest.fixture(name="admin")
def admin_fixture(session):
    persona = crear_usuario(session)
    persona.es_admin = True
    session.add(persona)
    session.commit()
    return persona


def _log_de(session, dueno):
    hoy = local_today(dueno.timezone)
    habit = crear_habito(session, dueno, activo=True, activo_desde=hoy)
    return crear_log(session, dueno, habit, fecha_local=hoy)


class TestHuellaPerceptual:
    def test_la_misma_imagen_recomprimida_sigue_coincidiendo(self, foto):
        """El motivo de usar dHash y no SHA-256: volver a guardar el JPEG cambia todos los
        bytes y no cambia la foto."""
        import io

        from PIL import Image

        original = foto()
        buffer = io.BytesIO()
        with Image.open(io.BytesIO(original)) as imagen:
            imagen.save(buffer, format="JPEG", quality=60)

        assert distancia_hamming(phash(original), phash(buffer.getvalue())) <= 10

    def test_dos_fotos_distintas_no_coinciden(self, foto):
        a = phash(foto(color=(200, 30, 30), tamano=(64, 48)))
        b = phash(foto(color=(20, 40, 220), tamano=(80, 80)))
        assert distancia_hamming(a, b) > 10

    def test_un_archivo_que_no_es_imagen_no_revienta(self):
        """Que no se pueda calcular la huella no puede impedir registrar el hábito."""
        assert phash(b"esto no es una imagen") is None


class TestReportes:
    def test_el_companero_puede_reportar(self, session, user, otro):
        emparejar(session, user, otro)
        log = _log_de(session, otro)

        reporte = moderation_service.reportar(session, user, log, ReportReason.NO_DEMUESTRA_HABITO)

        assert reporte.estado is ReportStatus.ABIERTO
        assert log.estado is LogStatus.EN_REVISION
        assert log.motivo_revision is ModerationFlag.REPORTADA

    def test_no_se_puede_reportar_lo_que_no_se_puede_ver(self, session, user, otro):
        """Sin la comprobación de pareja, este endpoint sería una forma de averiguar qué
        registros existen sin haberlos visto nunca."""
        log = _log_de(session, otro)
        with pytest.raises(ForbiddenError):
            moderation_service.reportar(session, user, log, ReportReason.OTRO)

    def test_no_se_reporta_la_evidencia_propia(self, session, user):
        log = _log_de(session, user)
        with pytest.raises(ConflictError) as error:
            moderation_service.reportar(session, user, log, ReportReason.OTRO)
        assert error.value.code == "reporte_propio"

    def test_reportar_dos_veces_no_alarga_la_cola(self, session, user, otro):
        emparejar(session, user, otro)
        log = _log_de(session, otro)
        moderation_service.reportar(session, user, log, ReportReason.OTRO)

        with pytest.raises(ConflictError) as error:
            moderation_service.reportar(session, user, log, ReportReason.OTRO)
        assert error.value.code == "reporte_duplicado"


class TestCola:
    def test_la_cola_atiende_lo_mas_antiguo_primero(self, session, user, otro, admin):
        """Una cola que se atiende por lo más reciente deja los casos viejos ahí para
        siempre, y son los que llevan más tiempo visibles."""
        emparejar(session, user, otro)
        primero = _log_de(session, otro)
        primero.estado = LogStatus.EN_REVISION
        segundo = _log_de(session, user)
        segundo.estado = LogStatus.EN_REVISION
        session.commit()

        ids = [log.id for log in moderation_service.cola(session)]
        assert ids == [primero.id, segundo.id]

    def test_solo_aparece_lo_pendiente(self, session, user, admin):
        _log_de(session, user)  # aprobado
        assert moderation_service.contar_pendientes(session) == 0


class TestDecisiones:
    def test_aprobar_devuelve_la_evidencia_a_su_sitio_y_cierra_los_reportes(
        self, session, user, otro, admin
    ):
        emparejar(session, user, otro)
        log = _log_de(session, otro)
        moderation_service.reportar(session, user, log, ReportReason.OTRO)

        moderation_service.aprobar(session, admin, log, "Se ve el libro perfectamente")

        assert log.estado is LogStatus.APROBADO
        assert log.reportes[0].estado is ReportStatus.RESUELTO_VALIDA
        assert log.moderado_por_id == admin.id

    def test_rechazar_revierte_el_xp_borra_el_objeto_y_avisa(self, session, user, admin, bucket):
        from app.models.enums import NotificationType
        from app.services import notifications

        log = _log_de(session, user)
        log.evidencia_key = "evidence/1/foto.jpg"
        bucket["evidence/1/foto.jpg"] = b"x"
        user.xp_total = 50
        session.commit()

        moderation_service.rechazar(session, admin, log, "No demuestra el hábito")

        assert log.estado is LogStatus.RECHAZADO
        assert log.xp_otorgado == 0
        assert user.xp_total == 40
        assert "evidence/1/foto.jpg" not in bucket
        avisos = notifications.listar(session, user)
        assert avisos[0].tipo is NotificationType.EVIDENCIA_RECHAZADA

    def test_rechazar_no_baja_de_nivel(self, session, user, admin):
        """Quitar un nivel que la persona vio ganar convierte un caso de moderación en un
        motivo para desinstalar. El XP revertido ya impide que ese fraude cuente."""
        log = _log_de(session, user)
        user.xp_total = 200
        user.nivel = 3
        session.commit()

        moderation_service.rechazar(session, admin, log)

        assert user.nivel == 3


class TestSuspension:
    def test_suspender_corta_las_sesiones(self, session, user, admin):
        from app.services import auth as auth_service

        auth_service.emitir_tokens(session, user)
        moderation_service.suspender_usuario(session, admin, user, "Contenido inapropiado")

        assert user.suspendido is True
        assert user.motivo_suspension == "Contenido inapropiado"
        activos = [t for t in user.refresh_tokens if t.revocado_en is None]
        assert activos == []

    def test_un_admin_no_se_suspende_a_si_mismo(self, session, admin):
        with pytest.raises(ConflictError) as error:
            moderation_service.suspender_usuario(session, admin, admin, "por probar")
        assert error.value.code == "suspension_propia"

    def test_se_puede_levantar(self, session, user, admin):
        moderation_service.suspender_usuario(session, admin, user, "Contenido inapropiado")
        moderation_service.levantar_suspension(session, admin, user)

        assert user.suspendido is False
        assert user.motivo_suspension is None
