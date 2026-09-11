"""Integraciones de actividad (PROJECT.md §7, Fase 4, tarea 2).

Ningún test habla con Strava: el proveedor se sustituye por uno de mentira, igual que el
bucket se sustituye por un diccionario (ADR-008). Lo que se prueba es todo lo que Kaizu
decide *con* lo que Strava conteste, que es donde están las reglas propias:

- una actividad solo cuenta si cumple deporte y mínimo;
- una actividad de un día ya cerrado se guarda pero no registra nada (ADR-016);
- el registro a mano gana al automático;
- la misma actividad no se importa dos veces aunque las ventanas se solapen;
- los tokens nunca se guardan en claro.
"""

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.core import crypto
from app.core.time import local_today
from app.integrations import strava
from app.integrations.base import ActividadExterna, Credenciales, CredencialesRechazadasError
from app.models.enums import (
    EstadoIntegracion,
    EvidenceType,
    IntegrationProvider,
    MetricaExterna,
)
from app.models.integration import ExternalActivity, IntegrationAccount
from app.services import integraciones as integraciones_service
from tests.factories import crear_habito, crear_log

CLAVE = "clave-de-pruebas-para-cifrar-tokens"


@pytest.fixture(name="strava_falso", autouse=True)
def strava_falso_fixture(monkeypatch):
    """Un Strava de mentira, con las credenciales puestas y actividades a la carta."""
    monkeypatch.setattr(strava.settings, "STRAVA_CLIENT_ID", "123")
    monkeypatch.setattr(strava.settings, "STRAVA_CLIENT_SECRET", "secreto")
    monkeypatch.setattr(crypto.settings, "INTEGRATIONS_SECRET_KEY", CLAVE)
    crypto._fernet.cache_clear()

    estado = {"actividades": [], "desconectado": False}

    def _canjear(code, redirect_uri):  # noqa: ANN001, ARG001
        return Credenciales(
            access_token="token-vivo",
            refresh_token="token-refresco",
            expira_en=datetime.now(UTC) + timedelta(hours=6),
            cuenta_externa_id="atleta-1",
            scope="activity:read",
        )

    def _listar(access_token, desde, limite=50):  # noqa: ANN001, ARG001
        return list(estado["actividades"])

    monkeypatch.setattr(integraciones_service.strava, "canjear_codigo", _canjear)
    monkeypatch.setattr(integraciones_service.strava, "listar_actividades", _listar)
    monkeypatch.setattr(
        integraciones_service.strava,
        "desconectar",
        lambda token: estado.update(desconectado=True),  # noqa: ARG005
    )
    yield estado
    crypto._fernet.cache_clear()


# La de `crear_usuario` en `tests/factories.py`.
ZONA_DEL_USUARIO = ZoneInfo("Europe/Madrid")


def actividad(
    *,
    externa_id: str = "a1",
    deporte: str = "Run",
    minutos: int = 35,
    km: Decimal | None = Decimal(6),
    hace_dias: int = 0,
) -> ActividadExterna:
    # A mediodía del día *de juego* del usuario, que es con el que compara el servicio.
    # Ni el día UTC ni el de calendario sirven: entre las 00:00 y las 04:00 de Madrid el
    # día que sigue abierto es el anterior, y la suite fallaba o pasaba según la hora.
    dia = local_today(ZONA_DEL_USUARIO.key) - timedelta(days=hace_dias)
    return ActividadExterna(
        externa_id=externa_id,
        nombre="Carrera de la mañana",
        deporte=deporte,
        comienzo=datetime.combine(dia, time(12), tzinfo=ZONA_DEL_USUARIO).astimezone(UTC),
        duracion_segundos=minutos * 60,
        distancia_metros=km * 1000 if km is not None else None,
    )


def conectar(session, user):  # noqa: ANN001
    return integraciones_service.conectar(session, user, "code", "http://localhost/callback")


def habito_verificado(session, user, **kwargs):  # noqa: ANN001
    """Un hábito activo que se verifica con carreras de al menos 30 minutos."""
    opciones = {"deporte": "Run", "metrica": MetricaExterna.DURACION, "minimo": Decimal(30)}
    opciones.update(kwargs)
    habit = crear_habito(
        session,
        user,
        nombre="Salir a correr",
        activo=True,
        activo_desde=local_today(ZONA_DEL_USUARIO.key) - timedelta(days=10),
        metrica_nombre="Tiempo",
        metrica_unidad="minutos",
    )
    return integraciones_service.configurar_verificacion(session, user, habit, **opciones)


class TestConexion:
    def test_conectar_guarda_los_tokens_cifrados(self, session, user):
        cuenta = conectar(session, user)

        assert cuenta.estado is EstadoIntegracion.CONECTADA
        assert "token-vivo" not in cuenta.access_token_cifrado
        assert crypto.descifrar(cuenta.access_token_cifrado) == "token-vivo"

    def test_reconectar_no_duplica_la_cuenta(self, session, user):
        conectar(session, user)
        conectar(session, user)

        cuentas = session.exec(IntegrationAccount.__table__.select()).all()
        assert len(cuentas) == 1

    def test_desconectar_revoca_y_borra_lo_importado(self, session, user, strava_falso):
        conectar(session, user)
        strava_falso["actividades"] = [actividad()]
        integraciones_service.sincronizar(session, user)

        integraciones_service.desconectar(session, user)

        assert strava_falso["desconectado"] is True
        assert integraciones_service.cuenta_de(session, user) is None
        assert session.exec(ExternalActivity.__table__.select()).all() == []

    def test_sin_clave_de_cifrado_no_hay_integraciones(self, monkeypatch):
        """Preferimos que la función no exista a guardar credenciales ajenas en claro."""
        monkeypatch.setattr(crypto.settings, "INTEGRATIONS_SECRET_KEY", "")
        crypto._fernet.cache_clear()
        assert integraciones_service.disponible() is False


class TestSincronizacion:
    def test_la_actividad_que_cumple_registra_el_habito(self, session, user, strava_falso):
        conectar(session, user)
        habit = habito_verificado(session, user)
        strava_falso["actividades"] = [actividad(minutos=35)]

        registros = integraciones_service.sincronizar(session, user)

        assert len(registros) == 1
        assert registros[0].habit_id == habit.id
        assert registros[0].tipo_evidencia is EvidenceType.DISPOSITIVO
        assert registros[0].valor_metrica == Decimal(35)

    def test_la_evidencia_de_dispositivo_da_el_xp_de_siempre(self, session, user, strava_falso):
        """Sin descuento: esta evidencia es más difícil de falsear que una foto, no menos."""
        conectar(session, user)
        habito_verificado(session, user)
        strava_falso["actividades"] = [actividad()]

        registros = integraciones_service.sincronizar(session, user)

        assert registros[0].xp_otorgado > 0
        session.refresh(user)
        assert user.xp_total == registros[0].xp_otorgado

    def test_la_actividad_corta_no_cuenta(self, session, user, strava_falso):
        conectar(session, user)
        habito_verificado(session, user, minimo=Decimal(30))
        strava_falso["actividades"] = [actividad(minutos=12)]

        assert integraciones_service.sincronizar(session, user) == []

    def test_otro_deporte_no_cuenta(self, session, user, strava_falso):
        conectar(session, user)
        habito_verificado(session, user, deporte="Run")
        strava_falso["actividades"] = [actividad(deporte="Ride")]

        assert integraciones_service.sincronizar(session, user) == []

    def test_sin_deporte_configurado_vale_cualquiera(self, session, user, strava_falso):
        conectar(session, user)
        habito_verificado(session, user, deporte=None)
        strava_falso["actividades"] = [actividad(deporte="Swim")]

        assert len(integraciones_service.sincronizar(session, user)) == 1

    def test_por_distancia_en_kilometros(self, session, user, strava_falso):
        conectar(session, user)
        habito_verificado(session, user, metrica=MetricaExterna.DISTANCIA, minimo=Decimal(5))
        strava_falso["actividades"] = [actividad(minutos=20, km=Decimal(7))]

        assert len(integraciones_service.sincronizar(session, user)) == 1

    def test_la_actividad_de_un_dia_cerrado_se_guarda_pero_no_registra(
        self, session, user, strava_falso
    ):
        """Registrarla reescribiría un HP y una racha ya contados (ADR-016). Pero la
        actividad se conserva: sin ella, "por qué no cuenta" no tiene respuesta."""
        conectar(session, user)
        habito_verificado(session, user)
        strava_falso["actividades"] = [actividad(hace_dias=3)]

        assert integraciones_service.sincronizar(session, user) == []
        assert len(integraciones_service.actividades_recientes(session, user)) == 1

    def test_la_misma_actividad_no_se_importa_dos_veces(self, session, user, strava_falso):
        conectar(session, user)
        habito_verificado(session, user)
        strava_falso["actividades"] = [actividad(externa_id="repetida")]

        integraciones_service.sincronizar(session, user)
        segundos = integraciones_service.sincronizar(session, user)

        assert segundos == []
        assert len(integraciones_service.actividades_recientes(session, user)) == 1

    def test_el_registro_a_mano_gana(self, session, user, strava_falso):
        """Quien ya subió su foto no recibe un segundo registro por la misma cosa."""
        conectar(session, user)
        habit = habito_verificado(session, user)
        crear_log(session, user, habit)
        strava_falso["actividades"] = [actividad()]

        assert integraciones_service.sincronizar(session, user) == []

    def test_el_habito_sin_verificacion_no_se_toca(self, session, user, strava_falso):
        conectar(session, user)
        crear_habito(session, user, activo=True, activo_desde=local_today(ZONA_DEL_USUARIO.key))
        strava_falso["actividades"] = [actividad()]

        assert integraciones_service.sincronizar(session, user) == []

    def test_las_credenciales_rechazadas_marcan_la_conexion_caducada(
        self, session, user, monkeypatch
    ):
        """El token caducó y el refresco ya no vale: la persona revocó el permiso desde
        Strava. Se marca la conexión y se avisa, en vez de seguir fallando en silencio."""
        cuenta = conectar(session, user)
        cuenta.expira_en = datetime.now(UTC) - timedelta(hours=1)
        session.add(cuenta)
        session.commit()

        def _refrescar_falla(refresh_token):  # noqa: ANN001, ARG001
            raise CredencialesRechazadasError("revocado")

        monkeypatch.setattr(integraciones_service.strava, "refrescar", _refrescar_falla)
        with pytest.raises(CredencialesRechazadasError):
            integraciones_service.sincronizar(session, user)

        session.refresh(cuenta)
        assert cuenta.estado is EstadoIntegracion.CADUCADA


class TestEndpoints:
    def test_el_estado_funciona_sin_nada_conectado(self, auth_client):
        respuesta = auth_client.get("/api/v1/integraciones")

        assert respuesta.status_code == 200
        assert respuesta.json()["conexion"] is None

    def test_no_se_puede_verificar_un_habito_sin_conectar_antes(self, auth_client, session, user):
        habit = crear_habito(session, user, activo=True)

        respuesta = auth_client.put(
            f"/api/v1/integraciones/habits/{habit.id}",
            json={"deporte": "Run", "metrica": "duracion", "minimo": 30},
        )

        assert respuesta.status_code == 409

    def test_configurar_y_quitar_la_verificacion(self, auth_client, session, user):
        conectar(session, user)
        habit = crear_habito(session, user, activo=True)

        puesta = auth_client.put(
            f"/api/v1/integraciones/habits/{habit.id}",
            json={"deporte": "Run", "metrica": "duracion", "minimo": 30},
        )
        assert puesta.status_code == 200
        assert puesta.json()["verificacion_fuente"] == IntegrationProvider.STRAVA

        quitada = auth_client.delete(f"/api/v1/integraciones/habits/{habit.id}")
        assert quitada.json()["verificacion_fuente"] is None

    def test_el_state_de_otra_cuenta_se_rechaza(self, auth_client, session, user):
        """El CSRF clásico de OAuth: el código de un tercero canjeado contra tu sesión."""
        from app.core.security import create_token
        from tests.factories import crear_usuario

        otra = crear_usuario(session)
        respuesta = auth_client.post(
            "/api/v1/integraciones/strava/callback",
            json={"code": "x", "state": create_token(str(otra.id), "access")},
        )

        assert respuesta.status_code == 400
        assert respuesta.json()["code"] == "state_de_otra_cuenta"
