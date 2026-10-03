"""Cierre de día: qué se anota, idempotencia y recuperación de atrasos.

Desde ADR-046 el cierre no quita ni da nada: anota cuántos hábitos tocaban y cuántos se
cumplieron, que es lo que pintan el resumen anual y el calendario. Estos tests cubren lo
que DECISIONS.md §3 exige y no se puede comprobar de otra forma: worker ejecutado dos
veces, días atrasados, día parcialmente cumplido y cambio de zona horaria.
"""

from datetime import date, timedelta

import pytest

from app.core import game
from app.models.enums import LogStatus
from app.models.habit import DIAS_LABORABLES, TODOS_LOS_DIAS
from app.services import dayclose as dayclose_service
from tests.factories import crear_habito, crear_log, crear_usuario

AYER = date(2026, 5, 11)  # lunes
ANTEAYER = date(2026, 5, 10)  # domingo


def _con_habitos(session, user, cuantos: int, dias=TODOS_LOS_DIAS):
    """Hábitos ya activos y contando desde antes de la ventana de los tests."""
    return [
        crear_habito(
            session,
            user,
            nombre=f"Hábito {n}",
            activo=True,
            activo_desde=date(2026, 1, 1),
            dias_programados=dias,
        )
        for n in range(cuantos)
    ]


class TestQueSeAnota:
    def test_el_dia_completo_queda_anotado_como_completo(self, session, user):
        habitos = _con_habitos(session, user, 4)
        for habit in habitos:
            crear_log(session, user, habit, fecha_local=AYER)

        cierre = dayclose_service.cerrar_dia(session, user, AYER)

        assert (cierre.habitos_programados, cierre.habitos_cumplidos) == (4, 4)
        assert cierre.dia_perfecto

    def test_el_dia_a_medias_queda_a_medias(self, session, user):
        habitos = _con_habitos(session, user, 4)
        crear_log(session, user, habitos[0], fecha_local=AYER)
        crear_log(session, user, habitos[1], fecha_local=AYER)

        cierre = dayclose_service.cerrar_dia(session, user, AYER)

        assert (cierre.habitos_programados, cierre.habitos_cumplidos) == (4, 2)
        assert not cierre.dia_perfecto

    def test_la_evidencia_rechazada_no_cuenta_como_cumplida(self, session, user):
        habitos = _con_habitos(session, user, 2)
        crear_log(session, user, habitos[0], fecha_local=AYER)
        crear_log(session, user, habitos[1], fecha_local=AYER, estado=LogStatus.RECHAZADO)

        cierre = dayclose_service.cerrar_dia(session, user, AYER)

        assert cierre.habitos_cumplidos == 1

    def test_la_evidencia_en_revision_si_cuenta(self, session, user):
        """Marcar algo como dudoso no puede dejar el día sin cumplir antes de que un humano
        lo mire: la cola protege a los demás, no castiga al que da un falso positivo."""
        habitos = _con_habitos(session, user, 2)
        crear_log(session, user, habitos[0], fecha_local=AYER)
        crear_log(session, user, habitos[1], fecha_local=AYER, estado=LogStatus.EN_REVISION)

        assert dayclose_service.cerrar_dia(session, user, AYER).habitos_cumplidos == 2

    def test_un_habito_no_programado_ese_dia_no_cuenta(self, session, user):
        """AYER es lunes y ANTEAYER domingo: el hábito de días laborables no cuenta el
        domingo, y sin esto un hábito de 5 días/semana saldría fallado los otros dos."""
        _con_habitos(session, user, 3, dias=DIAS_LABORABLES)

        cierre = dayclose_service.cerrar_dia(session, user, ANTEAYER)

        assert cierre.habitos_programados == 0

    def test_un_habito_activado_despues_no_cuenta_hacia_atras(self, session, user):
        """Los cambios entran en vigor al día siguiente: activar un hábito hoy no puede
        hacer que ayer aparezca como fallado."""
        crear_habito(session, user, activo=True, activo_desde=AYER + timedelta(days=1))

        assert dayclose_service.cerrar_dia(session, user, AYER).habitos_programados == 0


class TestIdempotencia:
    def test_cerrar_el_mismo_dia_dos_veces_no_lo_anota_dos_veces(self, session, user):
        """El worker ejecutado dos veces —un reintento, dos réplicas, una recuperación de
        backlog— no puede anotar dos veces el mismo día."""
        _con_habitos(session, user, 4)

        primero = dayclose_service.cerrar_dia(session, user, AYER)
        segundo = dayclose_service.cerrar_dia(session, user, AYER)

        assert primero is not None
        assert segundo is None

    def test_solo_queda_una_fila_de_cierre_por_dia(self, session, user):
        _con_habitos(session, user, 2)
        dayclose_service.cerrar_dia(session, user, AYER)
        dayclose_service.cerrar_dia(session, user, AYER)

        assert dayclose_service.ya_cerrado(session, user, AYER) is not None


class TestDiasAtrasados:
    def test_procesa_el_backlog_en_orden(self, session, user):
        habitos = _con_habitos(session, user, 2)
        user.fecha_ultimo_cierre = AYER - timedelta(days=3)
        # Solo el primero de los tres días pendientes está cumplido.
        for habit in habitos:
            crear_log(session, user, habit, fecha_local=AYER - timedelta(days=2))

        cerrados = dayclose_service.procesar_usuario(session, user, AYER)

        assert [c.fecha_local for c in cerrados] == [
            AYER - timedelta(days=2),
            AYER - timedelta(days=1),
            AYER,
        ]
        assert [c.habitos_cumplidos for c in cerrados] == [2, 0, 0]

    def test_no_cierra_dias_anteriores_al_registro(self, session):
        """Sin este corte, quien se registra hoy amanecería mañana con días fallados de
        antes de tener cuenta."""
        from app.core.time import local_game_date, local_today

        user = crear_usuario(session)
        pendientes = dayclose_service.dias_pendientes(user, local_today(user.timezone))
        assert all(d >= local_game_date(user.creado_en, user.timezone) for d in pendientes)

    def test_la_ventana_de_recuperacion_esta_acotada(self, session, user):
        user.fecha_ultimo_cierre = AYER - timedelta(days=400)
        pendientes = dayclose_service.dias_pendientes(user, AYER)

        assert len(pendientes) == game.MAX_DAY_CLOSE_BACKLOG_DAYS
        assert pendientes[-1] == AYER

    def test_sin_dias_pendientes_no_hace_nada(self, session, user):
        user.fecha_ultimo_cierre = AYER
        assert dayclose_service.dias_pendientes(user, AYER) == []

    def test_avanza_la_fecha_de_ultimo_cierre(self, session, user):
        _con_habitos(session, user, 1)
        dayclose_service.cerrar_dia(session, user, AYER)
        assert user.fecha_ultimo_cierre == AYER


class TestZonasHorarias:
    @pytest.mark.parametrize(
        ("zona", "instante_utc", "dia_esperado"),
        [
            # Madrid en verano es UTC+2: a las 02:05 UTC son las 04:05 locales del 12 y el
            # día que se cierra es el 11.
            ("Europe/Madrid", "2026-05-12T02:05:00+00:00", date(2026, 5, 11)),
            # Ciudad de México es UTC−6: a esa misma hora UTC allí es todavía el día 11 de
            # madrugada, y el día que le toca cerrar es el 10.
            ("America/Mexico_City", "2026-05-11T10:05:00+00:00", date(2026, 5, 10)),
        ],
    )
    def test_el_dia_a_cerrar_depende_de_la_zona(self, zona, instante_utc, dia_esperado):
        from datetime import datetime

        assert (
            dayclose_service.dia_a_cerrar(zona, datetime.fromisoformat(instante_utc))
            == dia_esperado
        )

    def test_el_corte_no_es_medianoche(self, session):
        """Quien registra su lectura a la 01:30 lo vive como 'anoche'. A la 01:00 local
        del día 12 el día 11 sigue abierto; solo se cierra al pasar el corte."""
        from datetime import datetime

        antes_del_corte = datetime.fromisoformat("2026-05-11T23:05:00+00:00")  # 01:05 en Madrid
        # El último día terminado es el 10: el 11 sigue abierto hasta las 04:00. Este test
        # afirmaba el 11, que es justo lo que su docstring dice que no debe pasar.
        assert dayclose_service.dia_a_cerrar("Europe/Madrid", antes_del_corte) == date(2026, 5, 10)

    def test_lo_registrado_a_la_una_y_media_cuenta_para_anoche(self, session, user):
        """La otra mitad del corte: no basta con cerrar a las 04:00, el registro de las
        01:30 tiene que caer en el día que se va a cerrar."""
        from freezegun import freeze_time

        from app.models.enums import EvidenceType
        from app.services import logs as logs_service

        habito = crear_habito(
            session,
            user,
            activo=True,
            activo_desde=date(2026, 1, 1),
            tipo_evidencia=EvidenceType.TEXTO,
        )
        # Madrid en mayo es UTC+2: las 01:30 del martes 12 son las 23:30 UTC del lunes.
        with freeze_time("2026-05-11 23:30:00"):
            log = logs_service.registrar(
                session, user, habito, texto="Veinte páginas antes de dormir"
            )

        cierre = dayclose_service.cerrar_dia(session, user, AYER)

        assert log.fecha_local == AYER
        assert (cierre.habitos_programados, cierre.habitos_cumplidos) == (1, 1)


class TestAvisoDelCierre:
    """Lo que se lee en la campana después de cerrar el día."""

    def test_dice_de_qué_día_habla_y_cuántas_se_hicieron(self, session, user):
        habitos = _con_habitos(session, user, 3)
        crear_log(session, user, habitos[0], fecha_local=AYER)

        dayclose_service.cerrar_dia(session, user, AYER)

        from sqlmodel import select

        from app.models.enums import NotificationType
        from app.models.notification import Notification

        (aviso,) = session.exec(
            select(Notification).where(
                Notification.user_id == user.id,
                Notification.tipo == NotificationType.DIA_CERRADO,
            )
        ).all()
        assert aviso.titulo == "Día cerrado: 1 de 3"
        # Llega a la mañana siguiente o días después, si se recuperan atrasos: sin la
        # fecha, siete días de ausencia son siete avisos idénticos.
        assert aviso.cuerpo == "El lunes 11 de mayo."
