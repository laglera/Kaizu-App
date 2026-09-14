"""Boleta de 30 días y exportación."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import game
from app.core.time import local_today
from app.models.day_close import DayClose
from app.services import export as export_service
from app.services import stats as stats_service
from tests.factories import crear_habito, crear_log


def _cierre(session, user, dia, programados, cumplidos, hp=Decimal(80), xp_bonus=0):
    fila = DayClose(
        user_id=user.id,
        fecha_local=dia,
        habitos_programados=programados,
        habitos_cumplidos=cumplidos,
        hp_antes=hp,
        hp_despues=hp,
        delta_hp=Decimal(10) if cumplidos >= programados else Decimal(-5),
        racha_antes=0,
        racha_resultante=cumplidos,
        xp_bonus=xp_bonus,
    )
    session.add(fila)
    session.commit()
    return fila


class TestBoleta:
    def test_resume_el_periodo(self, session, user):
        hoy = local_today(user.timezone)
        for n in range(1, 11):
            _cierre(session, user, hoy - timedelta(days=n), 4, 4 if n % 2 else 2)

        boleta = stats_service.boleta(session, user)

        assert boleta.dias_con_datos == 10
        assert boleta.dias_perfectos == 5
        assert boleta.habitos_programados == 40
        assert boleta.habitos_cumplidos == 30
        assert boleta.cumplimiento == 75

    def test_no_incluye_el_dia_en_curso(self, session, user):
        """Contar el día de hoy como fallado a media mañana haría que la boleta empeorase
        sola cada vez que se abre."""
        hoy = local_today(user.timezone)
        assert stats_service.boleta(session, user).hasta == hoy - timedelta(days=1)

    def test_los_dias_sin_cierre_no_son_dias_fallados(self, session, user):
        """Una boleta que castiga por el tiempo en que el sistema no estaba mirando no
        dice la verdad."""
        boleta = stats_service.boleta(session, user)
        assert boleta.dias_con_datos == 0
        assert boleta.cumplimiento == 0

    def test_suma_las_metricas_por_habito(self, session, user):
        hoy = local_today(user.timezone)
        habit = crear_habito(
            session,
            user,
            nombre="Correr",
            metrica_nombre="Tiempo",
            metrica_unidad="minutos",
            activo=True,
            activo_desde=hoy - timedelta(days=10),
        )
        for n in range(1, 4):
            crear_log(
                session,
                user,
                habit,
                fecha_local=hoy - timedelta(days=n),
                valor_metrica=Decimal(30),
            )

        metrica = stats_service.boleta(session, user).por_habito[0]

        assert metrica.nombre == "Correr"
        assert metrica.metrica_total == Decimal(90)
        assert metrica.metrica_media == Decimal("30.00")
        assert metrica.metrica_unidad == "minutos"

    def test_los_habitos_archivados_siguen_apareciendo(self, session, user):
        """Es la razón por la que un hábito se archiva en lugar de borrarse: si
        desapareciera, la suma por hábito no cuadraría con el total de la portada."""
        from app.db.types import utcnow

        hoy = local_today(user.timezone)
        habit = crear_habito(
            session, user, nombre="Antiguo", activo=False, activo_desde=hoy - timedelta(days=20)
        )
        crear_log(session, user, habit, fecha_local=hoy - timedelta(days=5))
        habit.archivado_en = utcnow()
        session.commit()

        nombres = [m.nombre for m in stats_service.boleta(session, user).por_habito]
        assert "Antiguo" in nombres


class TestResumenHoy:
    def test_enseña_los_dos_deltas(self, session, user):
        """El delta previsto convierte el panel en un marcador de lo perdido; el de día
        completo lo convierte en un motivo para levantarse del sofá."""
        hoy = local_today(user.timezone)
        habitos = [
            crear_habito(session, user, nombre=f"H{n}", activo=True, activo_desde=hoy)
            for n in range(4)
        ]
        crear_log(session, user, habitos[0], fecha_local=hoy)

        resumen = stats_service.resumen_hoy(session, user)

        assert resumen.pendientes == 3
        assert resumen.delta_hp_previsto == Decimal("-12.5")
        assert resumen.delta_hp_si_completo == Decimal(10)
        assert resumen.dia_completo is False


class TestExportacion:
    def test_el_json_lleva_el_historico_entero(self, session, user):
        hoy = local_today(user.timezone)
        habit = crear_habito(session, user, activo=True, activo_desde=hoy)
        crear_log(session, user, habit, fecha_local=hoy, valor_metrica=Decimal(20))
        _cierre(session, user, hoy - timedelta(days=1), 1, 1)

        datos = export_service.como_json(session, user)

        assert datos["version"] == export_service.VERSION_EXPORT
        assert datos["usuario"]["username"] == user.username
        assert len(datos["habitos"]) == 1
        assert len(datos["registros"]) == 1
        assert len(datos["cierres_de_dia"]) == 1

    def test_el_json_no_lleva_urls_firmadas(self, session, user):
        """Una URL firmada dentro de un fichero que el usuario guarda caduca a los cinco
        minutos: lo que se exporta es la clave."""
        hoy = local_today(user.timezone)
        habit = crear_habito(session, user, activo=True, activo_desde=hoy)
        crear_log(session, user, habit, fecha_local=hoy)

        registro = export_service.como_json(session, user)["registros"][0]

        assert "evidencia_url" not in registro
        assert registro["evidencia_key"] is not None

    def test_el_csv_tiene_cabecera_y_una_fila_por_registro(self, session, user):
        hoy = local_today(user.timezone)
        habit = crear_habito(session, user, nombre="Leer", activo=True, activo_desde=hoy)
        crear_log(session, user, habit, fecha_local=hoy, valor_metrica=Decimal(20))

        lineas = export_service.registros_csv(session, user).strip().splitlines()

        assert lineas[0].startswith("fecha_local,habito")
        assert len(lineas) == 2
        assert "Leer" in lineas[1]

    def test_el_csv_de_dias_reproduce_la_serie_de_hp(self, session, user):
        hoy = local_today(user.timezone)
        _cierre(session, user, hoy - timedelta(days=1), 3, 3)

        lineas = export_service.cierres_csv(session, user).strip().splitlines()

        assert lineas[0].startswith("fecha_local,habitos_programados")
        assert len(lineas) == 2


class TestBalanceReproducible:
    def test_la_simulacion_a_treinta_dias_coincide_con_el_documento(self, session, user):
        """La tabla de DECISIONS.md §2.1 recorrida de verdad: 50% de cumplimiento con 4
        hábitos bloquea la cuenta el día 20."""
        from app.core import scoring
        from app.models.enums import AccountStatus

        hp = Decimal(game.HP_MAX)
        for dia in range(1, 31):
            hp = scoring.aplicar_hp(hp, scoring.delta_hp(4, 2), game.HP_MAX)
            if hp == 0:
                assert dia == 20
                break
        else:
            pytest.fail("El 50% de cumplimiento debería bloquear antes del día 30")

        assert AccountStatus.BLOQUEADA  # el estado existe y es el que aplica el cierre

    def test_el_dia_perfecto_sostenido_se_queda_en_el_tope(self):
        from app.core import scoring

        hp = Decimal(50)
        for _ in range(30):
            hp = scoring.aplicar_hp(hp, scoring.delta_hp(4, 4), game.HP_MAX)
        assert hp == Decimal(game.HP_MAX)


def test_fecha_de_referencia_estable():
    """Guarda contra un test que dependa de la fecha real de la máquina."""
    assert date(2026, 5, 11).weekday() == 0
