"""Perfil, avatar y borrado de cuenta.

El borrado es lo que más se prueba aquí: es irreversible, y ADR-007 promete cascada real
—filas **y** objetos del bucket—, que es una promesa que solo un test puede sostener.
"""

from unittest.mock import patch

import pytest
from sqlmodel import select

from app.core.config import settings
from app.models.habit import Habit
from app.models.token import RefreshToken
from app.models.user import User
from tests.factories import PASSWORD_DE_PRUEBA, crear_habito, crear_usuario

API = settings.API_V1_PREFIX


# --- Lectura ---


def test_me_devuelve_el_perfil_completo(auth_client, user):
    respuesta = auth_client.get(f"{API}/users/me")

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["email"] == user.email
    assert cuerpo["username"] == user.username
    assert cuerpo["timezone"] == user.timezone


def test_el_perfil_publico_no_filtra_datos_personales(auth_client, session):
    otra_persona = crear_usuario(session)

    cuerpo = auth_client.get(f"{API}/users/{otra_persona.username}").json()

    # Es la pantalla que verá el compañero en Fase 2: ni correo ni fecha de nacimiento.
    assert "email" not in cuerpo
    assert "fecha_nacimiento" not in cuerpo
    assert cuerpo["username"] == otra_persona.username


def test_el_perfil_publico_necesita_sesion(client, session):
    otra_persona = crear_usuario(session)
    assert client.get(f"{API}/users/{otra_persona.username}").status_code == 401


def test_perfil_publico_de_alguien_que_no_existe(auth_client):
    assert auth_client.get(f"{API}/users/fantasma").status_code == 404


# --- Edición ---


def test_actualizar_perfil(auth_client):
    respuesta = auth_client.patch(
        f"{API}/users/me", json={"display_name": "Ale", "bio": "Aquí para mejorar"}
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["display_name"] == "Ale"
    assert respuesta.json()["bio"] == "Aquí para mejorar"


def test_cambiar_de_zona_horaria(auth_client):
    respuesta = auth_client.patch(f"{API}/users/me", json={"timezone": "America/Bogota"})
    assert respuesta.json()["timezone"] == "America/Bogota"


def test_no_se_admite_una_zona_horaria_inventada(auth_client):
    assert (
        auth_client.patch(f"{API}/users/me", json={"timezone": "Marte/Olympus"}).status_code == 422
    )


def test_el_perfil_no_deja_tocar_el_estado_del_juego(auth_client, user):
    """Un `PATCH` con XP y nivel tiene que ser inofensivo, no una subida de nivel gratis."""
    auth_client.patch(f"{API}/users/me", json={"xp_total": 999999, "nivel": 50, "coins": 1000})

    cuerpo = auth_client.get(f"{API}/users/me").json()
    assert cuerpo["xp_total"] == 0
    assert cuerpo["nivel"] == 1
    assert cuerpo["coins"] == 0


def test_el_consentimiento_de_evidencia_se_puede_retirar_y_volver_a_dar(auth_client):
    retirado = auth_client.patch(f"{API}/users/me", json={"consiente_evidencia": False})
    assert retirado.json()["consent_evidencia"] is False

    devuelto = auth_client.patch(f"{API}/users/me", json={"consiente_evidencia": True})
    assert devuelto.json()["consent_evidencia"] is True


# --- Avatar ---


def test_subir_avatar_guarda_la_clave_y_devuelve_url_firmada(auth_client, session, user):
    with (
        patch("app.storage.client.upload_bytes", return_value="k") as subida,
        patch("app.storage.client.signed_url", return_value="https://firmada/avatar.png"),
    ):
        respuesta = auth_client.put(
            f"{API}/users/me/avatar",
            files={"file": ("yo.png", b"contenido-de-imagen", "image/png")},
        )

    assert respuesta.status_code == 200
    assert respuesta.json()["avatar_url"] == "https://firmada/avatar.png"
    subida.assert_called_once()

    session.expire_all()
    recargado = session.get(User, user.id)
    # Se guarda la clave, nunca una URL pública (ADR-003).
    assert recargado.avatar_key.startswith(f"avatars/{user.id}/")
    assert "http" not in recargado.avatar_key


def test_el_avatar_tiene_que_ser_una_imagen(auth_client):
    respuesta = auth_client.put(
        f"{API}/users/me/avatar", files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "avatar_invalido"


def test_el_avatar_tiene_limite_de_tamano(auth_client):
    demasiado = b"x" * (settings.MAX_AVATAR_BYTES + 1)
    respuesta = auth_client.put(
        f"{API}/users/me/avatar", files={"file": ("enorme.png", demasiado, "image/png")}
    )
    assert respuesta.status_code == 400


def test_cambiar_de_avatar_borra_el_anterior(auth_client, session, user):
    user.avatar_key = f"avatars/{user.id}/viejo.png"
    session.add(user)
    session.commit()

    with (
        patch("app.storage.client.upload_bytes", return_value="k"),
        patch("app.storage.client.signed_url", return_value="https://firmada/x.png"),
        patch("app.storage.client.delete_object") as borrado,
    ):
        auth_client.put(
            f"{API}/users/me/avatar", files={"file": ("nuevo.png", b"imagen", "image/png")}
        )

    borrado.assert_called_once_with(f"avatars/{user.id}/viejo.png")


def test_si_el_bucket_no_responde_el_perfil_se_sirve_sin_avatar(auth_client, session, user):
    user.avatar_key = f"avatars/{user.id}/foto.png"
    session.add(user)
    session.commit()

    with patch("app.storage.client.signed_url", side_effect=RuntimeError("bucket caído")):
        respuesta = auth_client.get(f"{API}/users/me")

    # Un fallo del almacenamiento cuesta la foto, no la pantalla entera.
    assert respuesta.status_code == 200
    assert respuesta.json()["avatar_url"] is None


# --- Borrado de cuenta ---


def test_borrar_cuenta_exige_la_contrasena(auth_client):
    respuesta = auth_client.request(
        "DELETE", f"{API}/users/me", json={"password": "la-que-no-es-123"}
    )
    assert respuesta.status_code == 401


def test_borrar_cuenta_elimina_filas_y_objetos_del_bucket(auth_client, session, user):
    crear_habito(session, user)
    user_id = user.id

    with patch("app.storage.client.delete_prefix", return_value=3) as borrado:
        respuesta = auth_client.request(
            "DELETE", f"{API}/users/me", json={"password": PASSWORD_DE_PRUEBA}
        )

    assert respuesta.status_code == 200

    # Los dos prefijos del usuario, no solo el de evidencia: el avatar también es suyo.
    prefijos = {llamada.args[0] for llamada in borrado.call_args_list}
    assert prefijos == {f"evidence/{user_id}/", f"avatars/{user_id}/"}

    session.expire_all()
    assert session.get(User, user_id) is None
    assert session.exec(select(Habit).where(Habit.user_id == user_id)).all() == []
    assert session.exec(select(RefreshToken).where(RefreshToken.user_id == user_id)).all() == []


def test_si_falla_el_bucket_no_se_borra_la_fila(auth_client, session, user):
    """El orden importa: una fila borrada con objetos vivos deja fotos sin dueño."""
    user_id = user.id

    with patch("app.storage.client.delete_prefix", side_effect=RuntimeError("bucket caído")):
        respuesta = auth_client.request(
            "DELETE", f"{API}/users/me", json={"password": PASSWORD_DE_PRUEBA}
        )

    assert respuesta.status_code == 400
    assert respuesta.json()["code"] == "borrado_incompleto"
    session.expire_all()
    assert session.get(User, user_id) is not None


@pytest.mark.parametrize("metodo", ["GET", "PATCH", "DELETE"])
def test_el_perfil_propio_necesita_sesion(client, metodo):
    assert client.request(metodo, f"{API}/users/me", json={}).status_code == 401
