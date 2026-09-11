"""Compañero: invitación, aceptación, visibilidad y reacciones (DECISIONS.md §5).

Lo que más importa aquí no es el camino feliz sino la frontera: quién puede ver la
evidencia de quién. Es la primera vez en el producto que los datos de una persona los ve
otra, y una fuga por aquí son fotos personales.
"""

from datetime import timedelta

import pytest

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.time import local_today
from app.models.enums import BuddyStatus
from app.services import buddy as buddy_service
from app.services import habits as habits_service
from tests.factories import crear_habito, crear_log, crear_usuario, emparejar


@pytest.fixture(name="otro")
def otro_fixture(session):
    return crear_usuario(session)


class TestInvitacion:
    def test_el_codigo_no_se_guarda_en_claro(self, session, user):
        """Mismo criterio que los refresh tokens: quien lea una copia de la base de datos
        no puede emparejarse con nadie."""
        invitacion, codigo = buddy_service.invitar(session, user)
        assert invitacion.codigo_hash != codigo
        assert len(invitacion.codigo_hash) == 64

    def test_aceptar_empareja_a_los_dos(self, session, user, otro):
        _, codigo = buddy_service.invitar(session, user)
        relacion = buddy_service.aceptar(session, otro, codigo)

        assert relacion.estado is BuddyStatus.ACEPTADA
        assert buddy_service.companero_actual(session, user).id == otro.id
        assert buddy_service.companero_actual(session, otro).id == user.id

    def test_invitar_de_nuevo_invalida_el_enlace_anterior(self, session, user, otro):
        """Con dos enlaces vivos, dos personas distintas pueden abrirlos el mismo día y
        una se lleva un error que no entiende."""
        _, viejo = buddy_service.invitar(session, user)
        buddy_service.invitar(session, user)

        with pytest.raises(NotFoundError):
            buddy_service.aceptar(session, otro, viejo)

    def test_no_se_puede_ser_el_propio_companero(self, session, user):
        _, codigo = buddy_service.invitar(session, user)
        with pytest.raises(ConflictError) as error:
            buddy_service.aceptar(session, user, codigo)
        assert error.value.code == "companero_propio"

    def test_un_codigo_caducado_no_sirve(self, session, user, otro):
        from app.db.types import utcnow

        invitacion, codigo = buddy_service.invitar(session, user)
        invitacion.expira_en = utcnow() - timedelta(minutes=1)
        session.add(invitacion)
        session.commit()

        with pytest.raises(NotFoundError) as error:
            buddy_service.aceptar(session, otro, codigo)
        assert error.value.code == "invitacion_invalida"

    def test_un_codigo_inventado_da_el_mismo_error_que_uno_caducado(self, session, otro):
        """Distinguirlos permitiría comprobar qué códigos han existido alguna vez."""
        with pytest.raises(NotFoundError) as error:
            buddy_service.aceptar(session, otro, "codigo-que-no-existe")
        assert error.value.code == "invitacion_invalida"

    def test_no_se_puede_tener_dos_companeros(self, session, user, otro):
        emparejar(session, user, otro)
        with pytest.raises(ConflictError) as error:
            buddy_service.invitar(session, user)
        assert error.value.code == "ya_tiene_companero"

    def test_quien_ya_se_emparejo_no_puede_aceptar_su_propio_enlace_viejo(
        self, session, user, otro
    ):
        _, codigo = buddy_service.invitar(session, user)
        tercero = crear_usuario(session)
        emparejar(session, user, tercero)

        with pytest.raises(ConflictError) as error:
            buddy_service.aceptar(session, otro, codigo)
        assert error.value.code == "solicitante_ya_emparejado"


class TestTerminar:
    def test_cualquiera_de_los_dos_puede_salir(self, session, user, otro):
        emparejar(session, user, otro)
        buddy_service.terminar(session, otro)

        assert buddy_service.companero_actual(session, user) is None
        assert buddy_service.companero_actual(session, otro) is None

    def test_terminar_sin_pareja_es_un_error_claro(self, session, user):
        with pytest.raises(NotFoundError) as error:
            buddy_service.terminar(session, user)
        assert error.value.code == "sin_companero"


class TestVisibilidad:
    def test_se_ve_el_dia_del_companero(self, session, user, otro):
        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        habit = crear_habito(session, otro, activo=True, activo_desde=hoy)
        crear_log(session, otro, habit, fecha_local=hoy)

        companero, dia, habitos, logs = buddy_service.dia_del_companero(session, user)

        assert companero.id == otro.id
        assert dia == hoy
        assert [h.id for h in habitos] == [habit.id]
        assert habit.id in logs

    def test_dice_cuándo_empiezan_los_hábitos_de_quien_acaba_de_elegirlos(
        self, session, user, otro
    ):
        """El día que empieza, su compañero no puede leer «hoy no le toca»."""
        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        manana = hoy + timedelta(days=1)
        crear_habito(session, otro, activo=True, activo_desde=manana)
        crear_habito(session, otro, activo=True, activo_desde=manana)

        assert habits_service.por_empezar(session, otro, hoy) == (2, manana)

    def test_sin_hábitos_elegidos_no_hay_nada_por_empezar(self, session, user, otro):
        emparejar(session, user, otro)
        crear_habito(session, otro, activo=False)

        assert habits_service.por_empezar(session, otro, local_today(otro.timezone)) == (0, None)

    def test_los_que_ya_cuentan_no_están_por_empezar(self, session, user, otro):
        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        crear_habito(session, otro, activo=True, activo_desde=hoy)

        assert habits_service.por_empezar(session, otro, hoy) == (1, None)

    def test_sin_pareja_no_hay_dia_que_ver(self, session, user):
        with pytest.raises(NotFoundError) as error:
            buddy_service.dia_del_companero(session, user)
        assert error.value.code == "sin_companero"

    def test_un_desconocido_no_puede_ver_nada(self, session, user, otro):
        with pytest.raises(ForbiddenError) as error:
            buddy_service.exigir_companeros(session, user, otro)
        assert error.value.code == "no_es_companero"

    def test_el_ex_companero_deja_de_ver(self, session, user, otro):
        """Terminar la pareja tiene que cortar el acceso de verdad, no solo esconder el
        enlace: son fotos personales."""
        emparejar(session, user, otro)
        buddy_service.terminar(session, user)

        with pytest.raises(ForbiddenError):
            buddy_service.exigir_companeros(session, user, otro)


class TestAplausos:
    def test_aplaudir_cuenta_una_vez_por_persona(self, session, user, otro):
        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        habit = crear_habito(session, otro, activo=True, activo_desde=hoy)
        log = crear_log(session, otro, habit, fecha_local=hoy)

        assert buddy_service.aplaudir(session, user, log) == 1
        assert buddy_service.aplaudir(session, user, log) == 1

    def test_se_puede_retirar_el_aplauso(self, session, user, otro):
        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        habit = crear_habito(session, otro, activo=True, activo_desde=hoy)
        log = crear_log(session, otro, habit, fecha_local=hoy)

        buddy_service.aplaudir(session, user, log)
        assert buddy_service.quitar_aplauso(session, user, log) == 0

    def test_no_se_aplaude_a_quien_no_es_tu_companero(self, session, user, otro):
        hoy = local_today(otro.timezone)
        habit = crear_habito(session, otro, activo=True, activo_desde=hoy)
        log = crear_log(session, otro, habit, fecha_local=hoy)

        with pytest.raises(ForbiddenError):
            buddy_service.aplaudir(session, user, log)

    def test_el_aplauso_avisa_al_autor(self, session, user, otro):
        from app.models.enums import NotificationType
        from app.services import notifications

        emparejar(session, user, otro)
        hoy = local_today(otro.timezone)
        habit = crear_habito(session, otro, activo=True, activo_desde=hoy)
        log = crear_log(session, otro, habit, fecha_local=hoy)

        buddy_service.aplaudir(session, user, log)

        avisos = notifications.listar(session, otro)
        assert avisos[0].tipo is NotificationType.BUDDY_REACCION
