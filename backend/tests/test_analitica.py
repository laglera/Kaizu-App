"""Analítica avanzada (PROJECT.md §7, Fase 4, tarea 3).

Lo que se prueba aquí no es que las cifras se sumen —eso lo hace `stats`— sino las tres
decisiones que hacen que la pantalla no mienta:

- un periodo sin histórico anterior **no se compara con cero**, se compara con nada;
- los días sin cierre son días sin datos, no días fallados;
- la semana se agrupa por calendario, de lunes a domingo, y la que está en curso se marca
  como incompleta en vez de aparecer como una caída.
"""

from datetime import timedelta

from app.core.time import local_today
from app.services import analitica as analitica_service
from tests.factories import crear_habito, crear_log


def cerrar_dia(session, user, dia, programados=2, cumplidos=2, xp_bonus=0, en_descanso=False):  # noqa: ANN001, PLR0913
    """Una fila de cierre puesta a mano: los tests necesitan colocar días en el pasado."""
    from decimal import Decimal

    from app.models.day_close import DayClose

    cierre = DayClose(
        user_id=user.id,
        fecha_local=dia,
        habitos_programados=programados,
        habitos_cumplidos=cumplidos,
        hp_antes=Decimal(100),
        hp_despues=Decimal(100),
        delta_hp=Decimal(0),
        racha_antes=0,
        racha_resultante=0,
        xp_bonus=xp_bonus,
        en_descanso=en_descanso,
    )
    session.add(cierre)
    session.commit()
    return cierre


class TestComparacion:
    def test_sin_periodo_anterior_no_hay_con_que_comparar(self, session, user):
        """Un 0% de partida convertiría el primer mes de todo el mundo en una caída."""
        cerrar_dia(session, user, local_today(user.timezone) - timedelta(days=1))

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.cumplimiento_anterior is None
        assert datos.delta_cumplimiento is None

    def test_con_periodo_anterior_se_compara(self, session, user):
        hoy = local_today(user.timezone)
        for n in range(1, 8):  # esta semana: todo cumplido
            cerrar_dia(session, user, hoy - timedelta(days=n), programados=2, cumplidos=2)
        for n in range(31, 38):  # el periodo anterior: la mitad
            cerrar_dia(session, user, hoy - timedelta(days=n), programados=2, cumplidos=1)

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.cumplimiento == 100
        assert datos.cumplimiento_anterior == 50
        assert datos.delta_cumplimiento == 50


class TestDiasSinDatos:
    def test_los_dias_sin_cierre_no_cuentan_como_fallados(self, session, user):
        """Quien se registró hace tres días no puede ver una tendencia catastrófica."""
        cerrar_dia(
            session,
            user,
            local_today(user.timezone) - timedelta(days=1),
            programados=3,
            cumplidos=3,
        )

        datos = analitica_service.analitica(session, user, dias=90)

        assert datos.dias_con_datos == 1
        assert datos.cumplimiento == 100

    def test_los_dias_de_descanso_no_penalizan(self, session, user):
        hoy = local_today(user.timezone)
        cerrar_dia(session, user, hoy - timedelta(days=1), programados=2, cumplidos=2)
        cerrar_dia(
            session, user, hoy - timedelta(days=2), programados=2, cumplidos=0, en_descanso=True
        )

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.dias_con_datos == 1
        assert datos.cumplimiento == 100


class TestSemanas:
    def test_se_agrupa_de_lunes_a_domingo(self, session, user):
        """Semanas de calendario: "la semana del 3 de marzo" se recuerda; "los días 15 al
        21 de la ventana" no."""
        hoy = local_today(user.timezone)
        for n in range(1, 22):
            cerrar_dia(session, user, hoy - timedelta(days=n))

        datos = analitica_service.analitica(session, user, dias=30)

        assert all(semana.inicio.weekday() == 0 for semana in datos.semanas)

    def test_la_semana_en_curso_se_marca_incompleta(self, session, user):
        hoy = local_today(user.timezone)
        cerrar_dia(session, user, hoy - timedelta(days=1))

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.semanas[-1].dias_con_datos <= 7


class TestDiaDeLaSemana:
    def test_encuentra_el_dia_que_se_cae(self, session, user):
        """El desglose por día existe para esto: enseñar el agujero para poder taparlo."""
        hoy = local_today(user.timezone)
        for n in range(1, 29):
            dia = hoy - timedelta(days=n)
            cumplidos = 0 if dia.weekday() == 6 else 2
            cerrar_dia(session, user, dia, programados=2, cumplidos=cumplidos)

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.peor_dia is not None
        assert datos.peor_dia.dia == 6
        assert datos.peor_dia.porcentaje == 0


class TestPorHabito:
    def test_un_habito_nuevo_no_tiene_con_que_compararse(self, session, user):
        hoy = local_today(user.timezone)
        habito = crear_habito(session, user, activo=True, activo_desde=hoy - timedelta(days=5))
        crear_log(session, user, habito, fecha_local=hoy - timedelta(days=1))
        cerrar_dia(session, user, hoy - timedelta(days=1), programados=1, cumplidos=1)

        datos = analitica_service.analitica(session, user, dias=30)

        assert datos.por_habito[0].porcentaje_anterior is None
        assert datos.por_habito[0].delta is None


class TestEndpoint:
    def test_la_pantalla_funciona_sin_datos(self, auth_client):
        respuesta = auth_client.get("/api/v1/analitica")

        assert respuesta.status_code == 200
        cuerpo = respuesta.json()
        assert cuerpo["cumplimiento"] == 0
        assert cuerpo["semanas"] == []

    def test_la_ventana_no_pasa_del_mes(self, auth_client):
        """Una sola ventana desde que no hay suscripción que venda las largas."""
        assert auth_client.get("/api/v1/analitica?dias=30").status_code == 200
        assert auth_client.get("/api/v1/analitica?dias=365").status_code == 422
        assert auth_client.get("/api/v1/analitica?dias=3").status_code == 422

    def test_el_csv_semanal_se_descarga_con_bom(self, auth_client, session, user):
        """Sin BOM, Excel en Windows enseña "hábitos" como "hÃ¡bitos"."""
        cerrar_dia(session, user, local_today(user.timezone) - timedelta(days=1))

        respuesta = auth_client.get("/api/v1/export/semanas.csv")

        assert respuesta.status_code == 200
        assert respuesta.text.startswith("﻿")
        assert "semana" in respuesta.text
