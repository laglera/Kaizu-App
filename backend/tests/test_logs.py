"""Registrar evidencia: reglas de acceso, tipos, XP y deshacer.

Es el endpoint que más veces se llama en la vida del producto y el único que escribe en
el bucket, así que aquí se comprueba tanto la mecánica —qué XP se otorga, cuándo sube el
nivel— como las barreras: consentimiento, tipo de evidencia y día correcto.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import game
from app.core.errors import ConflictError, ForbiddenError
from app.core.time import local_today
from app.models.enums import Difficulty, EvidenceType, LogStatus, ModerationFlag
from app.services import logs as logs_service
from tests.factories import crear_habito, crear_usuario


@pytest.fixture(name="habito")
def habito_fixture(session, user):
    """Un hábito de foto, activo y contando desde ayer."""
    return crear_habito(
        session,
        user,
        activo=True,
        activo_desde=local_today(user.timezone) - timedelta(days=1),
    )


def _subir(session, user, habit, foto, **extra):
    archivo = logs_service.Archivo(
        contenido=foto(), content_type="image/jpeg", filename="evidencia.jpg"
    )
    return logs_service.registrar(session, user, habit, archivo=archivo, **extra)


class TestRegistrar:
    def test_registra_con_la_fecha_local_del_usuario(self, session, user, habito, foto):
        log = _subir(session, user, habito, foto)
        assert log.fecha_local == local_today(user.timezone)
        assert log.estado is LogStatus.APROBADO

    def test_la_evidencia_va_al_bucket_bajo_el_prefijo_del_usuario(
        self, session, user, habito, foto, bucket
    ):
        log = _subir(session, user, habito, foto)
        assert log.evidencia_key.startswith(f"evidence/{user.id}/")
        assert log.evidencia_key in bucket

    def test_se_guarda_la_huella_perceptual(self, session, user, habito, foto):
        """El pHash se calcula ahora aunque la detección de reutilización sea de Fase 3:
        la evidencia se borra a los 90 días y después no habría contra qué compararla."""
        log = _subir(session, user, habito, foto)
        assert log.evidencia_hash is not None
        assert len(log.evidencia_hash) == 16

    def test_la_foto_se_recomprime_a_jpeg_sin_exif(self, session, user, habito, foto, bucket):
        log = _subir(session, user, habito, foto)
        guardado = bucket[log.evidencia_key]
        assert guardado.startswith(b"\xff\xd8")  # cabecera JPEG
        assert b"Exif" not in guardado[:2048]

    def test_otorga_xp_y_lo_suma_al_usuario(self, session, user, habito, foto):
        log = _subir(session, user, habito, foto)
        assert log.xp_otorgado == game.XP_PER_HABIT  # dificultad fácil, sin racha
        assert user.xp_total == game.XP_PER_HABIT

    def test_la_dificultad_multiplica_el_xp(self, session, user, foto):
        dificil = crear_habito(
            session,
            user,
            dificultad=Difficulty.DIFICIL,
            activo=True,
            activo_desde=local_today(user.timezone),
        )
        assert _subir(session, user, dificil, foto).xp_otorgado == 20

    def test_subir_de_nivel_da_monedas(self, session, user, habito, foto):
        user.xp_total = 65  # el nivel 2 empieza en 70
        _subir(session, user, habito, foto)
        assert user.nivel == 2
        assert user.coins == game.COINS_LEVEL_UP

    def test_guarda_la_metrica_de_la_boleta(self, session, user, habito, foto):
        log = _subir(session, user, habito, foto, valor_metrica=Decimal(35))
        assert log.valor_metrica == Decimal(35)

    def test_no_se_puede_registrar_dos_veces_el_mismo_dia(self, session, user, habito, foto):
        _subir(session, user, habito, foto)
        with pytest.raises(ConflictError) as error:
            _subir(session, user, habito, foto)
        assert error.value.code == "ya_registrado"

    def test_el_doble_registro_no_deja_objetos_huerfanos(self, session, user, habito, foto, bucket):
        """Si el índice único rechaza el segundo insert, el objeto que ya se había subido
        no lo referencia nadie: hay que borrarlo o queda en el bucket para siempre."""
        _subir(session, user, habito, foto)
        with pytest.raises(ConflictError):
            _subir(session, user, habito, foto)
        assert len(bucket) == 1


class TestBarreras:
    def test_sin_consentimiento_no_se_sube_multimedia(self, session, habito, foto, user):
        """El consentimiento del art. 9 es separado y revocable: retirarlo tiene que
        impedir subir más, aunque no borre lo ya subido."""
        user.consent_evidencia_en = None
        session.add(user)
        session.commit()

        with pytest.raises(ForbiddenError) as error:
            _subir(session, user, habito, foto)
        assert error.value.code == "sin_consentimiento_evidencia"

    def test_el_habito_de_foto_no_se_cierra_con_texto(self, session, user, habito):
        from app.core.errors import BadRequestError

        with pytest.raises(BadRequestError) as error:
            logs_service.registrar(session, user, habito, texto="lo he hecho, palabra")
        assert error.value.code == "falta_evidencia"

    def test_un_habito_no_programado_hoy_no_se_puede_registrar(self, session, user, foto):
        from app.models.habit import dias_a_mascara

        hoy = local_today(user.timezone)
        # Solo programado el día opuesto de la semana al de hoy.
        otro_dia = (hoy.weekday() + 3) % 7
        habit = crear_habito(
            session,
            user,
            activo=True,
            activo_desde=hoy - timedelta(days=1),
            dias_programados=dias_a_mascara([otro_dia]),
        )
        with pytest.raises(ConflictError) as error:
            _subir(session, user, habit, foto)
        assert error.value.code == "habito_no_programado_hoy"

    def test_un_habito_que_empieza_manana_lo_dice_asi(self, session, user, foto):
        habit = crear_habito(
            session, user, activo=True, activo_desde=local_today(user.timezone) + timedelta(days=1)
        )
        with pytest.raises(ConflictError) as error:
            _subir(session, user, habit, foto)
        assert error.value.code == "habito_aun_no_activo"

    def test_el_habito_archivado_no_admite_registro(self, session, user, habito, foto):
        from app.db.types import utcnow

        habito.archivado_en = utcnow()
        session.add(habito)
        session.commit()

        with pytest.raises(ConflictError) as error:
            _subir(session, user, habito, foto)
        assert error.value.code == "habito_archivado"


class TestEvidenciaDeTexto:
    def test_el_texto_corto_se_rechaza(self, session, user):
        from app.core.errors import BadRequestError

        habit = crear_habito(
            session,
            user,
            tipo_evidencia=EvidenceType.TEXTO,
            activo=True,
            activo_desde=local_today(user.timezone),
        )
        with pytest.raises(BadRequestError) as error:
            logs_service.registrar(session, user, habit, texto="ya")
        assert error.value.code == "texto_insuficiente"

    def test_el_texto_valido_se_guarda_sin_tocar_el_bucket(self, session, user, bucket):
        habit = crear_habito(
            session,
            user,
            tipo_evidencia=EvidenceType.TEXTO,
            activo=True,
            activo_desde=local_today(user.timezone),
        )
        log = logs_service.registrar(session, user, habit, texto="He meditado 15 minutos")
        assert log.evidencia_texto == "He meditado 15 minutos"
        assert log.evidencia_key is None
        assert bucket == {}


class TestReutilizacionDeEvidencia:
    def test_la_misma_foto_otro_dia_entra_en_revision(self, session, user, foto):
        """La detección de trampas del pHash: subir la foto de ayer no aprueba el día
        solo, lo manda a la cola."""
        hoy = local_today(user.timezone)
        uno = crear_habito(
            session, user, nombre="Uno", activo=True, activo_desde=hoy - timedelta(days=1)
        )
        dos = crear_habito(
            session, user, nombre="Dos", activo=True, activo_desde=hoy - timedelta(days=1)
        )

        primero = _subir(session, user, uno, foto)
        segundo = _subir(session, user, dos, foto)

        assert primero.estado is LogStatus.APROBADO
        assert segundo.estado is LogStatus.EN_REVISION
        assert segundo.motivo_revision is ModerationFlag.DUPLICADA

    def test_una_foto_distinta_no_se_marca(self, session, user, foto):
        hoy = local_today(user.timezone)
        uno = crear_habito(
            session, user, nombre="Uno", activo=True, activo_desde=hoy - timedelta(days=1)
        )
        dos = crear_habito(
            session, user, nombre="Dos", activo=True, activo_desde=hoy - timedelta(days=1)
        )

        _subir(session, user, uno, foto)
        otra = logs_service.Archivo(
            contenido=foto(color=(10, 220, 40), tamano=(80, 80)),
            content_type="image/jpeg",
            filename="otra.jpg",
        )
        segundo = logs_service.registrar(session, user, dos, archivo=otra)

        assert segundo.estado is LogStatus.APROBADO

    def test_la_foto_de_otra_persona_no_cuenta_como_reutilizada(self, session, user, foto):
        """Dos personas fotografiando la misma portada de libro no están haciendo trampa,
        y comparar contra la tabla entera haría que cada subida creciera con los usuarios."""
        hoy = local_today(user.timezone)
        habit = crear_habito(session, user, activo=True, activo_desde=hoy)
        _subir(session, user, habit, foto)

        otra_persona = crear_usuario(session)
        su_habito = crear_habito(session, otra_persona, activo=True, activo_desde=hoy)

        assert _subir(session, otra_persona, su_habito, foto).estado is LogStatus.APROBADO


class TestDeshacer:
    def test_deshacer_devuelve_el_xp_y_borra_el_objeto(self, session, user, habito, foto, bucket):
        log = _subir(session, user, habito, foto)
        clave = log.evidencia_key

        logs_service.borrar(session, user, log)

        assert user.xp_total == 0
        assert clave not in bucket

    def test_no_se_puede_deshacer_un_dia_cerrado(self, session, user, habito, foto):
        log = _subir(session, user, habito, foto)
        log.fecha_local = date(2020, 1, 1)
        session.add(log)
        session.commit()

        with pytest.raises(ConflictError) as error:
            logs_service.borrar(session, user, log)
        assert error.value.code == "dia_cerrado"

    def test_no_se_puede_deshacer_lo_que_esta_en_revision(self, session, user, habito, foto):
        """Si se pudiera, la respuesta a que te marquen una evidencia sería borrarla y
        volver a subirla."""
        log = _subir(session, user, habito, foto)
        log.estado = LogStatus.EN_REVISION
        session.add(log)
        session.commit()

        with pytest.raises(ConflictError) as error:
            logs_service.borrar(session, user, log)
        assert error.value.code == "log_en_revision"


class TestDiaEnCurso:
    def test_solo_lista_los_habitos_que_cuentan_hoy(self, session, user):
        from app.models.habit import dias_a_mascara

        hoy = local_today(user.timezone)
        crear_habito(session, user, nombre="Hoy sí", activo=True, activo_desde=hoy)
        crear_habito(
            session,
            user,
            nombre="Hoy no",
            activo=True,
            activo_desde=hoy,
            dias_programados=dias_a_mascara([(hoy.weekday() + 2) % 7]),
        )
        crear_habito(session, user, nombre="Inactivo", activo=False)

        nombres = [h.nombre for h in logs_service.habitos_del_dia(session, user)]
        assert nombres == ["Hoy sí"]


class TestDiaYaCerrado:
    """Un día cerrado no se reabre, ni cambiando de zona horaria."""

    def test_volver_a_un_día_cerrado_cambiando_de_zona_no_deja_registrarlo(
        self, session, user, habito, foto
    ):
        # Madrid, las 05:00 del día siguiente: el día ya se ha cerrado y ha restado vida.
        # En Los Ángeles aún son las 20:00 de ese mismo día, y cambiar la zona en el
        # perfil lo convierte otra vez en «hoy».
        from app.services import dayclose as dayclose_service

        dia = local_today(user.timezone)
        dayclose_service.cerrar_dia(session, user, dia)
        assert user.fecha_ultimo_cierre == dia

        with pytest.raises(ConflictError) as error:
            _subir(session, user, habito, foto)
        assert error.value.code == "dia_cerrado"
        assert user.xp_total == 0

    def test_tampoco_se_deshace_lo_que_el_cierre_ya_contó(self, session, user, habito, foto):
        from app.services import dayclose as dayclose_service

        log = _subir(session, user, habito, foto)
        dayclose_service.cerrar_dia(session, user, log.fecha_local)

        with pytest.raises(ConflictError) as error:
            logs_service.borrar(session, user, log)
        assert error.value.code == "dia_cerrado"
