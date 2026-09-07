"""Cabeceras de seguridad de la API (Fase 8, ADR-037).

Una cabecera de seguridad no se nota cuando está: se nota el día que falta, y para
entonces ya no hay quien reconstruya en qué despliegue se cayó. Por eso están aquí.
"""

from app.core.config import settings

API = settings.API_V1_PREFIX


def test_las_cabeceras_van_en_toda_respuesta(client):
    respuesta = client.get("/health")
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert respuesta.headers["x-frame-options"] == "DENY"
    assert respuesta.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in respuesta.headers["permissions-policy"]
    # La API sirve datos personales: que no se queden en ninguna caché por el camino.
    assert respuesta.headers["cache-control"] == "no-store"


def test_tambien_en_las_respuestas_de_error(client):
    """El middleware envuelve a la aplicación entera, así que una ruta que no existe —o
    un 401— sale con la misma protección que una respuesta buena."""
    respuesta = client.get(f"{API}/users/me")
    assert respuesta.status_code == 401
    assert respuesta.headers["x-content-type-options"] == "nosniff"


def test_hsts_solo_cuando_se_pide(client, monkeypatch):
    """Apagado por defecto a propósito: el navegador recuerda la cabecera por dominio, y
    un `localhost` marcado como solo-HTTPS estropea cualquier otro proyecto en ese puerto.
    """
    assert "strict-transport-security" not in client.get("/health").headers

    monkeypatch.setattr(settings, "HSTS_ENABLED", True)
    cabecera = client.get("/health").headers["strict-transport-security"]
    assert f"max-age={settings.HSTS_MAX_AGE}" in cabecera
    assert "includeSubDomains" in cabecera
    # `preload` no: entrar en la lista de los navegadores es fácil y salir tarda meses.
    assert "preload" not in cabecera
