"""Verificación del `id_token` de Google (Fase 7, ADR-035).

Estos tests sí ejercitan criptografía de verdad: firman con una clave RSA propia y hacen
pasar su JWKS por el de Google. Es la única forma de comprobar que la validación rechaza
lo que tiene que rechazar — otro emisor, otro destinatario, un `nonce` que no es el de
esta petición, una firma ajena — sin salir a la red.

Que el código se canjee de servidor a servidor no hace superflua esta comprobación: es lo
que permite mover el flujo sin que la seguridad dependa de por dónde llegó el token.
"""

from datetime import UTC, datetime, timedelta

import pytest
from jose import jwk, jwt

from app.identity import google

CLIENTE = "cliente-de-pruebas.apps.googleusercontent.com"
NONCE = "nonce-de-esta-peticion"


def _par_de_claves():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    privada = clave.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    publica = (
        clave.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    return privada, publica


@pytest.fixture(name="claves", scope="module")
def claves_fixture():
    """Dos pares: el de "Google" y el de un impostor. Generar RSA cuesta, y aquí basta con
    hacerlo una vez para todo el módulo."""
    return {"google": _par_de_claves(), "impostor": _par_de_claves()}


@pytest.fixture(name="jwks", autouse=True)
def jwks_fixture(claves, monkeypatch):
    monkeypatch.setattr(google.settings, "GOOGLE_CLIENT_ID", CLIENTE)
    monkeypatch.setattr(google.settings, "GOOGLE_CLIENT_SECRET", "secreto")

    publica = jwk.construct(claves["google"][1], "RS256").to_dict()
    publica.update({"kid": "kaizu-test", "use": "sig", "alg": "RS256"})
    # Los valores llegan como bytes y el JSON de Google los trae como texto.
    claves_json = {k: (v.decode() if isinstance(v, bytes) else v) for k, v in publica.items()}
    monkeypatch.setattr(google, "_jwks", lambda: {"keys": [claves_json]})
    return claves_json


def _id_token(claves, *, firmante: str = "google", **overrides) -> str:
    ahora = datetime.now(UTC)
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENTE,
        "sub": "110169484474386276334",
        "email": "Ana@Gmail.com",
        "email_verified": True,
        "name": "Ana",
        "nonce": NONCE,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(claims, claves[firmante][0], algorithm="RS256", headers={"kid": "kaizu-test"})


def test_un_id_token_bueno_da_la_identidad(claves):
    identidad = google.identidad_desde_id_token(_id_token(claves), NONCE)

    assert identidad.sub == "110169484474386276334"
    # Normalizado a minúsculas: sin esto, la misma persona sería dos cuentas distintas
    # para Postgres al buscar por correo.
    assert identidad.email == "ana@gmail.com"
    assert identidad.email_verificado is True
    assert identidad.nombre == "Ana"


def test_el_segundo_emisor_de_google_tambien_vale(claves):
    """Google usa los dos indistintamente; aceptar solo uno da un fallo intermitente."""
    identidad = google.identidad_desde_id_token(_id_token(claves, iss="accounts.google.com"), NONCE)
    assert identidad.sub


def test_un_token_firmado_por_otro_no_vale(claves):
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, firmante="impostor"), NONCE)


def test_un_token_para_otra_aplicacion_no_vale(claves):
    """El `aud` es lo que impide que sirva un token emitido para otra app de Google."""
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, aud="otra-app.apps"), NONCE)


def test_un_token_de_otro_emisor_no_vale(claves):
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, iss="https://evil.example"), NONCE)


def test_un_token_caducado_no_vale(claves):
    ayer = datetime.now(UTC) - timedelta(days=1)
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(
            _id_token(claves, iat=ayer, exp=ayer + timedelta(minutes=5)), NONCE
        )


def test_un_token_de_otra_peticion_no_vale(claves):
    """Es lo que aporta el `nonce`: un id_token válido capturado en otro sitio no entra."""
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, nonce="otro"), NONCE)


def test_un_token_sin_nonce_no_vale(claves):
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, nonce=None), NONCE)


def test_un_token_sin_correo_no_identifica_a_nadie(claves):
    with pytest.raises(google.GoogleError):
        google.identidad_desde_id_token(_id_token(claves, email=""), NONCE)


def test_el_correo_sin_confirmar_llega_marcado(claves):
    """Rechazarlo es decisión del servicio, no del proveedor: aquí solo se transmite."""
    identidad = google.identidad_desde_id_token(_id_token(claves, email_verified=False), NONCE)
    assert identidad.email_verificado is False


def test_el_correo_confirmado_como_cadena_tambien_cuenta(claves):
    identidad = google.identidad_desde_id_token(_id_token(claves, email_verified="true"), NONCE)
    assert identidad.email_verificado is True


def test_no_se_queda_con_la_foto_de_perfil(claves):
    """El avatar de Kaizu vive en su bucket y se firma en cada lectura (ADR-003)."""
    identidad = google.identidad_desde_id_token(
        _id_token(claves, picture="https://lh3.googleusercontent.com/foto"), NONCE
    )
    assert not hasattr(identidad, "foto")
