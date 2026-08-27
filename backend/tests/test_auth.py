"""Registro, sesión y credenciales.

El foco está en lo que puede costar caro: que un error no revele si una cuenta existe,
que la rotación de refresh detecte reuso, y que cambiar la contraseña cierre las sesiones
abiertas.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlmodel import select

from app.core.config import settings
from app.core.security import hash_token
from app.models.enums import TokenPurpose
from app.models.token import OneTimeToken, RefreshToken
from app.models.user import User
from app.services import auth as auth_service
from tests.factories import PASSWORD_DE_PRUEBA, crear_usuario

API = settings.API_V1_PREFIX


def _datos_registro(**overrides) -> dict:
    datos = {
        "email": "nuevo@ejemplo.es",
        "username": "nuevo",
        "password": "contrasena-larga-123",
        "fecha_nacimiento": "2000-03-01",
        "timezone": "Europe/Madrid",
        "acepta_terminos": True,
        "consiente_evidencia": True,
    }
    datos.update(overrides)
    return datos


# --- Registro ---


def test_signup_crea_usuario_con_estado_inicial_de_juego(client, session):
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro())

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["email"] == "nuevo@ejemplo.es"
    assert cuerpo["nivel"] == 1
    assert cuerpo["xp_total"] == 0
    assert float(cuerpo["hp_actual"]) == 100.0
    assert cuerpo["racha_actual"] == 0
    assert cuerpo["email_verificado"] is False
    assert cuerpo["consent_evidencia"] is True


def test_signup_normaliza_email_y_username_a_minusculas(client):
    client.post(
        f"{API}/auth/signup", json=_datos_registro(email="MAYUS@Ejemplo.ES", username="MayUs")
    )
    respuesta = client.post(
        f"{API}/auth/login",
        json={"identificador": "mayus@ejemplo.es", "password": "contrasena-larga-123"},
    )
    assert respuesta.status_code == 200


def test_signup_con_email_repetido_no_revela_que_existe(client):
    client.post(f"{API}/auth/signup", json=_datos_registro())
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(username="otro"))

    assert respuesta.status_code == 409
    # El mensaje no puede distinguirse del de cualquier otro rechazo: si dijera "ese
    # correo ya está registrado", el formulario de alta sería un buscador de cuentas.
    assert "correo" not in respuesta.json()["detail"].lower()
    assert respuesta.json()["code"] == "registro_rechazado"


def test_signup_con_username_repetido_si_lo_dice(client):
    """El username sí es público: ocultarlo no protege nada y deja al usuario a ciegas."""
    client.post(f"{API}/auth/signup", json=_datos_registro())
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(email="otro@ejemplo.es"))

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "username_ocupado"


def test_signup_rechaza_menores_de_la_edad_minima(client):
    hoy = date.today()
    casi = hoy.replace(year=hoy.year - settings.MIN_SIGNUP_AGE) + timedelta(days=1)
    respuesta = client.post(
        f"{API}/auth/signup", json=_datos_registro(fecha_nacimiento=casi.isoformat())
    )
    assert respuesta.status_code == 422


def test_signup_acepta_justo_al_cumplir_la_edad_minima(client):
    hoy = date.today()
    justo = hoy.replace(year=hoy.year - settings.MIN_SIGNUP_AGE)
    respuesta = client.post(
        f"{API}/auth/signup", json=_datos_registro(fecha_nacimiento=justo.isoformat())
    )
    assert respuesta.status_code == 201


def test_signup_exige_aceptar_los_terminos(client):
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(acepta_terminos=False))
    assert respuesta.status_code == 422


def test_signup_sin_consentimiento_de_evidencia_crea_la_cuenta_igual(client):
    """El consentimiento del art. 9 es separado: negarlo no impide tener cuenta."""
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(consiente_evidencia=False))
    assert respuesta.status_code == 201
    assert respuesta.json()["consent_evidencia"] is False


def test_signup_rechaza_zona_horaria_inventada(client):
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(timezone="Marte/Olympus"))
    assert respuesta.status_code == 422


@pytest.mark.parametrize("password", ["corta", "a" * 73])
def test_signup_rechaza_contrasenas_fuera_de_limites(client, password):
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(password=password))
    assert respuesta.status_code == 422


@pytest.mark.parametrize("username", ["ab", "con espacio", "Mayús", "a" * 21, "guion-medio"])
def test_signup_rechaza_usernames_no_validos(client, username):
    respuesta = client.post(f"{API}/auth/signup", json=_datos_registro(username=username))
    assert respuesta.status_code == 422


def test_signup_emite_token_de_verificacion(client, session):
    client.post(f"{API}/auth/signup", json=_datos_registro())
    tokens = session.exec(
        select(OneTimeToken).where(OneTimeToken.proposito == TokenPurpose.VERIFICAR_EMAIL)
    ).all()
    assert len(tokens) == 1


# --- Login ---


def test_login_con_email_o_con_username(client, user):
    for identificador in (user.email, user.username):
        respuesta = client.post(
            f"{API}/auth/login",
            json={"identificador": identificador, "password": PASSWORD_DE_PRUEBA},
        )
        assert respuesta.status_code == 200
        assert respuesta.json()["token_type"] == "bearer"


def test_login_da_el_mismo_error_con_cuenta_inexistente_y_con_password_mala(client, user):
    sin_cuenta = client.post(
        f"{API}/auth/login",
        json={"identificador": "nadie@ejemplo.es", "password": "loquesea-123456"},
    )
    mal_password = client.post(
        f"{API}/auth/login", json={"identificador": user.email, "password": "incorrecta-123456"}
    )

    assert sin_cuenta.status_code == mal_password.status_code == 401
    assert sin_cuenta.json() == mal_password.json()


def test_login_expone_la_caducidad_del_access_token(client, user):
    respuesta = client.post(
        f"{API}/auth/login", json={"identificador": user.email, "password": PASSWORD_DE_PRUEBA}
    )
    assert respuesta.json()["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


# --- Rotación de refresh ---


def _login(client, user) -> dict:
    return client.post(
        f"{API}/auth/login", json={"identificador": user.email, "password": PASSWORD_DE_PRUEBA}
    ).json()


def test_refresh_rota_el_token(client, user):
    inicial = _login(client, user)
    respuesta = client.post(f"{API}/auth/refresh", json={"refresh_token": inicial["refresh_token"]})

    assert respuesta.status_code == 200
    assert respuesta.json()["refresh_token"] != inicial["refresh_token"]


def test_reusar_un_refresh_ya_rotado_revoca_toda_la_familia(client, user, session):
    inicial = _login(client, user)
    segundo = client.post(
        f"{API}/auth/refresh", json={"refresh_token": inicial["refresh_token"]}
    ).json()

    # El atacante presenta el token viejo, que el cliente legítimo ya rotó.
    reuso = client.post(f"{API}/auth/refresh", json={"refresh_token": inicial["refresh_token"]})
    assert reuso.status_code == 401
    assert reuso.json()["code"] == "refresh_reusado"

    # Y el token que sí era válido cae con la familia: ante la duda, se corta la sesión.
    tras_la_purga = client.post(
        f"{API}/auth/refresh", json={"refresh_token": segundo["refresh_token"]}
    )
    assert tras_la_purga.status_code == 401
    activos = session.exec(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.revocado_en.is_(None)
        )
    ).all()
    assert activos == []


def test_refresh_caducado_no_sirve(client, user, session):
    inicial = _login(client, user)
    guardado = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(inicial["refresh_token"]))
    ).one()
    guardado.expira_en = datetime.now(UTC) - timedelta(seconds=1)
    session.add(guardado)
    session.commit()

    respuesta = client.post(f"{API}/auth/refresh", json={"refresh_token": inicial["refresh_token"]})
    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "refresh_caducado"


def test_refresh_desconocido_no_sirve(client):
    respuesta = client.post(f"{API}/auth/refresh", json={"refresh_token": "inventado"})
    assert respuesta.status_code == 401


def test_logout_invalida_solo_esa_sesion(client, user):
    movil = _login(client, user)
    portatil = _login(client, user)

    client.post(f"{API}/auth/logout", json={"refresh_token": movil["refresh_token"]})

    assert (
        client.post(
            f"{API}/auth/refresh", json={"refresh_token": movil["refresh_token"]}
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"{API}/auth/refresh", json={"refresh_token": portatil["refresh_token"]}
        ).status_code
        == 200
    )


def test_logout_all_cierra_todas(client, auth_client, user):
    movil = _login(client, user)
    portatil = _login(client, user)

    respuesta = auth_client.post(f"{API}/auth/logout-all")
    assert respuesta.status_code == 200

    for sesion in (movil, portatil):
        assert (
            client.post(
                f"{API}/auth/refresh", json={"refresh_token": sesion["refresh_token"]}
            ).status_code
            == 401
        )


# --- Verificación de email ---


def test_verificar_email_marca_la_cuenta(client, session):
    client.post(f"{API}/auth/signup", json=_datos_registro())
    token = auth_service._emitir_token_unico(  # noqa: SLF001
        session,
        session.exec(select(User).where(User.email == "nuevo@ejemplo.es")).one(),
        TokenPurpose.VERIFICAR_EMAIL,
        timedelta(hours=1),
    )

    respuesta = client.post(f"{API}/auth/verify-email", json={"token": token})
    assert respuesta.status_code == 200
    assert respuesta.json()["email_verificado"] is True


def test_un_token_de_verificacion_solo_sirve_una_vez(client, session):
    user = crear_usuario(session, verificado=False)
    token = auth_service._emitir_token_unico(  # noqa: SLF001
        session, user, TokenPurpose.VERIFICAR_EMAIL, timedelta(hours=1)
    )

    assert client.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 200
    assert client.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 401


def test_pedir_un_enlace_nuevo_invalida_el_anterior(client, session):
    user = crear_usuario(session, verificado=False)
    viejo = auth_service._emitir_token_unico(  # noqa: SLF001
        session, user, TokenPurpose.VERIFICAR_EMAIL, timedelta(hours=1)
    )
    nuevo = auth_service._emitir_token_unico(  # noqa: SLF001
        session, user, TokenPurpose.VERIFICAR_EMAIL, timedelta(hours=1)
    )

    assert client.post(f"{API}/auth/verify-email", json={"token": viejo}).status_code == 401
    assert client.post(f"{API}/auth/verify-email", json={"token": nuevo}).status_code == 200


def test_un_token_de_verificacion_no_sirve_para_resetear_la_password(client, session):
    user = crear_usuario(session, verificado=False)
    token = auth_service._emitir_token_unico(  # noqa: SLF001
        session, user, TokenPurpose.VERIFICAR_EMAIL, timedelta(hours=1)
    )

    respuesta = client.post(
        f"{API}/auth/reset-password", json={"token": token, "password": "otra-contrasena-123"}
    )
    assert respuesta.status_code == 401


# --- Restablecer contraseña ---


def test_forgot_password_responde_igual_exista_o_no_la_cuenta(client, user):
    existe = client.post(f"{API}/auth/forgot-password", json={"email": user.email})
    no_existe = client.post(f"{API}/auth/forgot-password", json={"email": "nadie@ejemplo.es"})

    assert existe.status_code == no_existe.status_code == 200
    assert existe.json() == no_existe.json()


def test_reset_password_cambia_la_clave_y_cierra_las_sesiones(client, user, session):
    sesion = _login(client, user)
    auth_service.solicitar_reset_password(session, user.email)
    token_guardado = session.exec(
        select(OneTimeToken).where(OneTimeToken.proposito == TokenPurpose.RESET_PASSWORD)
    ).one()
    # El token en claro solo existe en el correo: para el test se emite uno conocido.
    token = auth_service._emitir_token_unico(  # noqa: SLF001
        session, user, TokenPurpose.RESET_PASSWORD, timedelta(minutes=30)
    )
    assert token_guardado is not None

    respuesta = client.post(
        f"{API}/auth/reset-password", json={"token": token, "password": "nueva-contrasena-123"}
    )
    assert respuesta.status_code == 200

    # La sesión que estaba abierta deja de valer: quien pudo pedir el reset pudo ser un
    # atacante con acceso al correo.
    assert (
        client.post(
            f"{API}/auth/refresh", json={"refresh_token": sesion["refresh_token"]}
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"{API}/auth/login",
            json={"identificador": user.email, "password": "nueva-contrasena-123"},
        ).status_code
        == 200
    )


def test_cambiar_password_exige_la_actual(auth_client):
    respuesta = auth_client.post(
        f"{API}/auth/change-password",
        json={"password_actual": "la-que-no-es-123", "password": "nueva-contrasena-123"},
    )
    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "password_incorrecta"


def test_cambiar_password_cierra_las_sesiones_abiertas(client, auth_client, user):
    sesion = _login(client, user)

    respuesta = auth_client.post(
        f"{API}/auth/change-password",
        json={"password_actual": PASSWORD_DE_PRUEBA, "password": "nueva-contrasena-123"},
    )
    assert respuesta.status_code == 200
    assert (
        client.post(
            f"{API}/auth/refresh", json={"refresh_token": sesion["refresh_token"]}
        ).status_code
        == 401
    )


# --- Access token ---


def test_endpoint_protegido_sin_token_da_401(client):
    assert client.get(f"{API}/users/me").status_code == 401


def test_endpoint_protegido_con_token_invalido_da_401(client):
    client.headers["Authorization"] = "Bearer no-es-un-jwt"
    assert client.get(f"{API}/users/me").status_code == 401


def test_un_refresh_no_vale_como_access_token(client, user):
    sesion = _login(client, user)
    client.headers["Authorization"] = f"Bearer {sesion['refresh_token']}"
    assert client.get(f"{API}/users/me").status_code == 401


def test_el_token_de_una_cuenta_borrada_deja_de_valer(auth_client, session, user):
    """El access token se valida contra la base de datos, no solo por su firma."""
    session.delete(user)
    session.commit()
    assert auth_client.get(f"{API}/users/me").status_code == 401
