"""Entrar con Google (PROJECT.md §7, Fase 7, ADR-035).

Ningún test habla con Google: el proveedor se sustituye por uno de mentira, igual que el
bucket se sustituye por un diccionario (ADR-008). Lo que se prueba es todo lo que Kaizu
decide *con* lo que Google conteste, que es donde están las reglas propias:

- un correo que Google no ha confirmado no entra;
- una cuenta nueva no se crea sola: falta la edad y los términos, que Google no da;
- el mismo `sub` con otro correo sigue siendo la misma cuenta;
- un `state` que no es el que guardó este navegador no vale;
- desvincular Google sin tener contraseña dejaría a alguien fuera, y no se permite;
- y, desde la Fase 8, que una cuenta sin contraseña pueda borrarse confirmando con
  Google, que es lo que la Fase 7 dejó sin salida (ADR-038).

La verificación criptográfica del `id_token` vive en `test_google_id_token.py`.
"""

from datetime import date
from unittest.mock import patch

import pytest

from app.core import security
from app.core.config import settings
from app.identity.google import IdentidadGoogle
from app.models.user import User
from app.services import google as google_service
from tests.factories import PASSWORD_DE_PRUEBA, crear_usuario

API = settings.API_V1_PREFIX

SUB = "110169484474386276334"
EMAIL = "ana@gmail.com"


@pytest.fixture(name="google")
def google_falso(monkeypatch):
    """Un Google de mentira, con las credenciales puestas y la identidad a la carta.

    `canjear_codigo` guarda con qué se le llamó: varias comprobaciones —el `nonce`, la URI
    de vuelta— solo se pueden hacer mirando lo que se le pasó al proveedor.
    """
    monkeypatch.setattr(google_service.google.settings, "GOOGLE_CLIENT_ID", "cliente.apps")
    monkeypatch.setattr(google_service.google.settings, "GOOGLE_CLIENT_SECRET", "secreto")

    estado = {
        "identidad": IdentidadGoogle(sub=SUB, email=EMAIL, email_verificado=True, nombre="Ana"),
        "llamadas": [],
    }

    def _canjear(code, redirect_uri, nonce):  # noqa: ANN001
        estado["llamadas"].append({"code": code, "redirect_uri": redirect_uri, "nonce": nonce})
        return estado["identidad"]

    monkeypatch.setattr(google_service.google, "canjear_codigo", _canjear)
    return estado


def _inicio(client) -> str:
    """Empieza el vaivén y devuelve el `state` que el frontend tendría que guardar."""
    respuesta = client.get(f"{API}/auth/google/inicio")
    assert respuesta.status_code == 200
    return respuesta.json()["state"]


def _callback(client, state: str, *, esperado: str | None = None, code: str = "codigo-de-google"):
    return client.post(
        f"{API}/auth/google/callback",
        json={"code": code, "state": state, "state_esperado": esperado if esperado else state},
    )


def _datos_alta(token: str, **overrides) -> dict:
    datos = {
        "registro_token": token,
        "username": "ana",
        "fecha_nacimiento": "1995-06-15",
        "timezone": "Europe/Madrid",
        "acepta_terminos": True,
        "consiente_evidencia": True,
    }
    datos.update(overrides)
    return datos


# --- Inerte sin credenciales ---


def test_sin_credenciales_el_metodo_no_se_ofrece(client):
    assert client.get(f"{API}/auth/metodos").json() == {"password": True, "google": False}


def test_sin_credenciales_el_inicio_responde_que_no_esta_configurado(client):
    respuesta = client.get(f"{API}/auth/google/inicio")
    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "google_inactivo"


def test_con_credenciales_el_metodo_se_ofrece(client, google):  # noqa: ARG001
    assert client.get(f"{API}/auth/metodos").json()["google"] is True


# --- La ida ---


def test_el_inicio_devuelve_la_url_de_google_y_el_state(client, google):  # noqa: ARG001
    cuerpo = client.get(f"{API}/auth/google/inicio").json()

    assert cuerpo["url"].startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "client_id=cliente.apps" in cuerpo["url"]
    assert "scope=openid+email+profile" in cuerpo["url"]
    claims = security.decode_token(cuerpo["state"], "oauth_state")
    assert claims["proposito"] == "entrar"
    # El `nonce` de la URL y el del `state` son el mismo: es lo que permite comprobar
    # después que el `id_token` responde a esta petición y no a otra.
    assert f"nonce={claims['nonce']}" in cuerpo["url"]


def test_el_state_no_vale_como_access_token(client, google):  # noqa: ARG001
    state = _inicio(client)
    respuesta = client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {state}"})
    assert respuesta.status_code == 401


# --- La vuelta ---


def test_un_state_distinto_del_guardado_no_vale(client, google):
    state = _inicio(client)
    otro = _inicio(client)

    respuesta = _callback(client, state, esperado=otro)

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_no_coincide"
    assert google["llamadas"] == []  # ni se ha llegado a hablar con Google


def test_un_state_inventado_no_vale(client, google):  # noqa: ARG001
    respuesta = _callback(client, "esto-no-es-un-state")
    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_invalido"


def test_un_state_de_vincular_no_sirve_para_entrar(client, auth_client, google):  # noqa: ARG001
    state = auth_client.get(f"{API}/auth/google/vincular").json()["state"]

    respuesta = _callback(client, state)

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_de_otro_uso"


def test_el_nonce_del_state_es_el_que_se_le_pasa_a_google(client, google):
    state = _inicio(client)
    _callback(client, state)

    claims = security.decode_token(state, "oauth_state")
    assert google["llamadas"][0]["nonce"] == claims["nonce"]
    assert google["llamadas"][0]["redirect_uri"].endswith("/entrar/google")


def test_un_correo_que_google_no_ha_confirmado_no_entra(client, google, session):
    google["identidad"] = IdentidadGoogle(
        sub=SUB, email=EMAIL, email_verificado=False, nombre="Ana"
    )

    respuesta = _callback(client, _inicio(client))

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "email_google_sin_verificar"
    assert session.exec(_todos_los_usuarios()).all() == []


# --- Alta ---


def test_una_cuenta_nueva_no_se_crea_sola(client, google, session):  # noqa: ARG001
    cuerpo = _callback(client, _inicio(client)).json()

    # Google no dice la edad ni acepta los términos por nadie: el vaivén termina en un
    # registro pendiente, no en una cuenta (DECISIONS.md §6.1).
    assert cuerpo["tokens"] is None
    assert cuerpo["registro"]["email"] == EMAIL
    assert cuerpo["registro"]["nombre"] == "Ana"
    assert cuerpo["registro"]["username_sugerido"] == "ana"
    assert session.exec(_todos_los_usuarios()).all() == []


def test_completar_el_registro_crea_la_cuenta_sin_contrasena(client, google, session):  # noqa: ARG001
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    respuesta = client.post(f"{API}/auth/google/completar", json=_datos_alta(token))

    assert respuesta.status_code == 201
    creado = session.exec(_todos_los_usuarios()).one()
    assert creado.email == EMAIL
    assert creado.google_sub == SUB
    assert creado.password_hash is None
    # Google ya confirmó el correo: mandar un enlace para confirmar lo mismo sobraría.
    assert creado.email_verificado is True
    # Y los tokens que devuelve sirven de verdad.
    me = client.get(
        f"{API}/users/me",
        headers={"Authorization": f"Bearer {respuesta.json()['access_token']}"},
    )
    assert me.json()["email"] == EMAIL


def test_el_username_sugerido_esquiva_los_que_estan_cogidos(client, google, session):  # noqa: ARG001
    crear_usuario(session, username="ana")

    cuerpo = _callback(client, _inicio(client)).json()

    assert cuerpo["registro"]["username_sugerido"] == "ana2"


def test_completar_respeta_la_edad_minima(client, google):  # noqa: ARG001
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    respuesta = client.post(
        f"{API}/auth/google/completar",
        json=_datos_alta(token, fecha_nacimiento=date.today().isoformat()),
    )

    assert respuesta.status_code == 422


def test_completar_exige_aceptar_los_terminos(client, google):  # noqa: ARG001
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    respuesta = client.post(
        f"{API}/auth/google/completar", json=_datos_alta(token, acepta_terminos=False)
    )

    assert respuesta.status_code == 422


def test_completar_con_un_username_ocupado_lo_dice(client, google, session):  # noqa: ARG001
    crear_usuario(session, username="ana")
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    respuesta = client.post(f"{API}/auth/google/completar", json=_datos_alta(token))

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "username_ocupado"


def test_el_correo_del_alta_no_se_puede_falsear(client, google, session):  # noqa: ARG001
    """El cuerpo no lleva `email`: va dentro del token firmado y se ignora lo demás."""
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    client.post(f"{API}/auth/google/completar", json=_datos_alta(token, email="otra@ejemplo.es"))

    assert session.exec(_todos_los_usuarios()).one().email == EMAIL


def test_un_token_de_registro_inventado_no_crea_nada(client, google, session):  # noqa: ARG001
    respuesta = client.post(f"{API}/auth/google/completar", json=_datos_alta("inventado"))

    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "registro_caducado"
    assert session.exec(_todos_los_usuarios()).all() == []


def test_un_token_de_registro_no_vale_como_access_token(client, google):  # noqa: ARG001
    """El `sub` de Google es numérico, como el id de un usuario: si el tipo del token no
    se comprobara, este token abriría la cuenta con ese id."""
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]

    respuesta = client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 401


def test_el_mismo_registro_no_crea_dos_cuentas(client, google, session):  # noqa: ARG001
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]
    client.post(f"{API}/auth/google/completar", json=_datos_alta(token))

    segunda = client.post(f"{API}/auth/google/completar", json=_datos_alta(token, username="ana2"))

    assert segunda.status_code == 409
    assert len(session.exec(_todos_los_usuarios()).all()) == 1


# --- Entrar en una cuenta que ya existe ---


def test_la_segunda_vez_entra_sin_pasar_por_el_registro(client, google, session):  # noqa: ARG001
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]
    client.post(f"{API}/auth/google/completar", json=_datos_alta(token))

    cuerpo = _callback(client, _inicio(client)).json()

    assert cuerpo["registro"] is None
    assert cuerpo["tokens"]["access_token"]
    assert len(session.exec(_todos_los_usuarios()).all()) == 1


def test_si_google_cambia_el_correo_sigue_siendo_la_misma_cuenta(client, google, session):
    token = _callback(client, _inicio(client)).json()["registro"]["registro_token"]
    client.post(f"{API}/auth/google/completar", json=_datos_alta(token))
    # El correo de una cuenta de Google puede cambiar; el `sub` no. Por eso se guarda el
    # `sub` y no el correo (ADR-035).
    google["identidad"] = IdentidadGoogle(
        sub=SUB, email="ana.nueva@gmail.com", email_verificado=True, nombre="Ana"
    )

    cuerpo = _callback(client, _inicio(client)).json()

    assert cuerpo["tokens"] is not None
    assert len(session.exec(_todos_los_usuarios()).all()) == 1


def test_un_correo_ya_registrado_se_vincula_en_vez_de_fallar(client, google, session):
    """Quien controla ese buzón ya podía entrar pidiendo un restablecimiento: vincular no
    abre ninguna puerta nueva y evita una pantalla sin salida (ADR-035)."""
    existente = crear_usuario(session, email=EMAIL, username="anita")

    cuerpo = _callback(client, _inicio(client)).json()

    assert cuerpo["tokens"] is not None
    session.refresh(existente)
    assert existente.google_sub == SUB
    # Y conserva su contraseña: vincular no se lleva por delante la otra forma de entrar.
    assert existente.password_hash is not None


def test_vincular_al_entrar_da_por_verificado_el_correo(client, google, session):  # noqa: ARG001
    existente = crear_usuario(session, email=EMAIL, username="anita", verificado=False)

    _callback(client, _inicio(client))

    session.refresh(existente)
    assert existente.email_verificado is True


# --- Vincular y desvincular desde el perfil ---


def test_vincular_desde_el_perfil(auth_client, google, session, user):  # noqa: ARG001
    inicio = auth_client.get(f"{API}/auth/google/vincular").json()

    respuesta = auth_client.post(
        f"{API}/auth/google/vincular",
        json={
            "code": "codigo",
            "state": inicio["state"],
            "state_esperado": inicio["state"],
        },
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["google_vinculado"] is True
    session.refresh(user)
    assert user.google_sub == SUB


def test_un_state_de_otra_cuenta_no_vincula(auth_client, google, session):  # noqa: ARG001
    otro = crear_usuario(session)
    ajeno = google_service.iniciar("vincular", otro).state

    respuesta = auth_client.post(
        f"{API}/auth/google/vincular",
        json={"code": "codigo", "state": ajeno, "state_esperado": ajeno},
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_de_otra_cuenta"


def test_no_se_puede_vincular_un_google_que_ya_es_de_otro(auth_client, google, session):  # noqa: ARG001
    otro = crear_usuario(session)
    otro.google_sub = SUB
    session.add(otro)
    session.commit()
    inicio = auth_client.get(f"{API}/auth/google/vincular").json()

    respuesta = auth_client.post(
        f"{API}/auth/google/vincular",
        json={"code": "c", "state": inicio["state"], "state_esperado": inicio["state"]},
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "google_en_otra_cuenta"


def test_desvincular_deja_la_cuenta_con_su_contrasena(auth_client, google, session, user):  # noqa: ARG001
    user.google_sub = SUB
    session.add(user)
    session.commit()

    respuesta = auth_client.delete(f"{API}/auth/google")

    assert respuesta.status_code == 200
    assert respuesta.json()["google_vinculado"] is False
    session.refresh(user)
    assert user.google_sub is None


def test_desvincular_sin_contrasena_dejaria_a_la_persona_fuera(auth_client, google, session, user):  # noqa: ARG001
    user.google_sub = SUB
    user.password_hash = None
    session.add(user)
    session.commit()

    respuesta = auth_client.delete(f"{API}/auth/google")

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "sin_otra_forma_de_entrar"
    session.refresh(user)
    assert user.google_sub == SUB


# --- La primera contraseña ---


def test_ponerse_la_primera_contrasena_habilita_el_login_normal(auth_client, client, session, user):
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()

    respuesta = auth_client.post(
        f"{API}/auth/set-password", json={"password": "contrasena-larga-456"}
    )

    assert respuesta.status_code == 200
    entrada = client.post(
        f"{API}/auth/login",
        json={"identificador": user.email, "password": "contrasena-larga-456"},
    )
    assert entrada.status_code == 200


def test_no_se_puede_poner_contrasena_si_ya_hay_una(auth_client):
    """Cambiarla exige saber la anterior; esta ruta no puede ser el atajo que lo salta."""
    respuesta = auth_client.post(
        f"{API}/auth/set-password", json={"password": "contrasena-larga-456"}
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["code"] == "ya_tiene_password"


def test_una_cuenta_de_google_sin_contrasena_no_entra_con_cualquiera(client, session):
    user = crear_usuario(session, email="sologoogle@ejemplo.es")
    user.password_hash = None
    session.add(user)
    session.commit()

    respuesta = client.post(
        f"{API}/auth/login",
        json={"identificador": "sologoogle@ejemplo.es", "password": PASSWORD_DE_PRUEBA},
    )

    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "credenciales_invalidas"


def test_el_perfil_dice_como_se_puede_entrar(auth_client):
    cuerpo = auth_client.get(f"{API}/users/me").json()
    assert cuerpo["tiene_password"] is True
    assert cuerpo["google_vinculado"] is False


def _todos_los_usuarios():
    from sqlmodel import select

    return select(User)


# --- Borrar la cuenta sin tener contraseña (Fase 8, ADR-038) ---


def _confirmacion(auth_client, *, code: str = "codigo-de-google") -> dict:
    """Hace el vaivén de confirmación y devuelve los tres campos que espera el borrado."""
    inicio = auth_client.get(f"{API}/auth/google/confirmar").json()
    return {
        "google_code": code,
        "google_state": inicio["state"],
        "google_state_esperado": inicio["state"],
    }


def test_una_cuenta_solo_de_google_puede_borrarse_confirmando_con_google(
    auth_client, google, session, user
):  # noqa: ARG001
    """La Fase 7 dejó esto imposible: el borrado exigía contraseña y estas cuentas no
    tienen ninguna, así que ejercer la supresión pasaba por inventarse una credencial."""
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()
    user_id = user.id

    with patch("app.storage.client.delete_prefix", return_value=0):
        respuesta = auth_client.request(
            "DELETE", f"{API}/users/me", json=_confirmacion(auth_client)
        )

    assert respuesta.status_code == 200
    assert session.get(User, user_id) is None


def test_sin_confirmar_nada_no_se_borra(auth_client, google, session, user):  # noqa: ARG001
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()

    respuesta = auth_client.request("DELETE", f"{API}/users/me", json={})

    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "falta_confirmacion"
    assert session.get(User, user.id) is not None


def test_confirmar_con_otra_cuenta_de_google_no_vale(auth_client, google, session, user):
    """El caso del ordenador compartido: se pasa por Google, pero se entra con otra cuenta.
    Se compara el `sub`, no el correo, que es el que no cambia (ADR-035)."""
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()

    google["identidad"] = IdentidadGoogle(
        sub="otro-sub-distinto", email=EMAIL, email_verificado=True, nombre="Otra"
    )
    respuesta = auth_client.request("DELETE", f"{API}/users/me", json=_confirmacion(auth_client))

    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "google_de_otra_cuenta"
    assert session.get(User, user.id) is not None


def test_teniendo_contrasena_google_no_la_sustituye(auth_client, google, session, user):  # noqa: ARG001
    """Cuál de las dos pruebas toca lo decide la cuenta, no quien pide el borrado: si se
    pudiera elegir, quien tuviera las dos se saltaría la que no conoce."""
    user.google_sub = SUB
    session.add(user)
    session.commit()

    respuesta = auth_client.request("DELETE", f"{API}/users/me", json=_confirmacion(auth_client))

    assert respuesta.status_code == 401
    assert respuesta.json()["code"] == "password_incorrecta"
    assert session.get(User, user.id) is not None


def test_un_state_de_vincular_no_sirve_para_confirmar_un_borrado(
    auth_client, google, session, user
):  # noqa: ARG001
    """Son dos endpoints con dos comprobaciones distintas detrás, aunque vuelvan por la
    misma pantalla: lo que las separa va firmado dentro del `state`."""
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()

    state = auth_client.get(f"{API}/auth/google/vincular").json()["state"]
    respuesta = auth_client.request(
        "DELETE",
        f"{API}/users/me",
        json={
            "google_code": "codigo-de-google",
            "google_state": state,
            "google_state_esperado": state,
        },
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_de_otro_uso"
    assert session.get(User, user.id) is not None


def test_el_state_de_otra_sesion_no_confirma_este_borrado(auth_client, google, session, user):  # noqa: ARG001
    user.password_hash = None
    user.google_sub = SUB
    session.add(user)
    session.commit()
    otro = crear_usuario(session, email="otro@ejemplo.es", username="otro")
    ajeno = google_service.iniciar("confirmar", otro).state

    respuesta = auth_client.request(
        "DELETE",
        f"{API}/users/me",
        json={"google_code": "c", "google_state": ajeno, "google_state_esperado": ajeno},
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "state_de_otra_cuenta"
    assert session.get(User, user.id) is not None


def test_la_confirmacion_vuelve_por_la_pantalla_del_perfil(auth_client, google):
    """No se declara una URI de redirección nueva a propósito: cada una hay que darla de
    alta a mano en la consola de Google, y la que se olvide falla solo en producción."""
    auth_client.get(f"{API}/auth/google/confirmar")
    assert google_service.redirect_uri("confirmar") == google_service.redirect_uri("vincular")
