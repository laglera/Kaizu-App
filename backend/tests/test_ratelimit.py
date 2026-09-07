"""Límite de peticiones en el borde (Fase 8, ADR-036).

Lo que se comprueba aquí no es que el contador sepa contar, sino las tres decisiones que
tiene tomadas y que se podrían deshacer sin darse cuenta: que el freno del login sea por
IP y no por cuenta —o cualquiera dejaría fuera a cualquiera—, que el de los correos sí sea
por dirección, y que la cabecera `X-Forwarded-For` no se lea cuando no hay proxy delante.
"""

import pytest

from app.core import ratelimit
from app.core.config import settings
from app.core.errors import TooManyRequestsError
from tests.factories import PASSWORD_DE_PRUEBA, crear_usuario

API = settings.API_V1_PREFIX


class _PeticionFalsa:
    """Lo mínimo que `ip_del_cliente` mira de una petición."""

    def __init__(self, ip: str | None, reenviada: str | None = None) -> None:
        self.client = type("C", (), {"host": ip})() if ip else None
        self.headers = {"x-forwarded-for": reenviada} if reenviada else {}


# --- El contador ---


def test_deja_pasar_hasta_el_limite_y_corta_el_siguiente(limitador):
    regla = ratelimit.REGLAS["login"]
    for _ in range(regla.peticiones):
        limitador.consumir("login", "1.2.3.4")

    with pytest.raises(TooManyRequestsError) as error:
        limitador.consumir("login", "1.2.3.4")
    assert error.value.status_code == 429
    # Sin `Retry-After` la respuesta obliga a adivinar, y quien adivina reintenta en bucle.
    assert error.value.retry_after >= 1


def test_la_ventana_es_deslizante_y_no_fija(limitador):
    """Diez al final de una ventana fija más diez al principio de la siguiente son veinte
    seguidas, que es justo lo que el límite dice que no se puede."""
    regla = ratelimit.REGLAS["login"]
    for i in range(regla.peticiones):
        limitador.consumir("login", "1.2.3.4", ahora=1000.0 + i)

    # Un segundo antes de que caduque la primera marca sigue cortando.
    with pytest.raises(TooManyRequestsError):
        limitador.consumir("login", "1.2.3.4", ahora=1000.0 + regla.ventana_segundos - 1)
    # Y en cuanto la primera sale de la ventana, entra una.
    limitador.consumir("login", "1.2.3.4", ahora=1000.0 + regla.ventana_segundos + 1)


def test_cada_sujeto_lleva_su_cuenta(limitador):
    for _ in range(ratelimit.REGLAS["login"].peticiones):
        limitador.consumir("login", "1.2.3.4")
    limitador.consumir("login", "5.6.7.8")


def test_dos_reglas_no_comparten_cupo(limitador):
    """El cupo de intentos de contraseña no se puede agotar registrándose."""
    for _ in range(ratelimit.REGLAS["signup"].peticiones):
        limitador.consumir("signup", "1.2.3.4")
    limitador.consumir("login", "1.2.3.4")


def test_apagado_no_cuenta_nada():
    """Con `RATE_LIMIT_BACKEND=ninguno` —lo que usa el resto de la suite— no corta nunca."""
    assert settings.RATE_LIMIT_BACKEND == "ninguno"
    for _ in range(ratelimit.REGLAS["login"].peticiones * 3):
        ratelimit.consumir("login", "1.2.3.4")


# --- De quién es la petición ---


def test_sin_proxy_declarado_no_se_cree_la_cabecera(monkeypatch):
    """`X-Forwarded-For` la escribe quien quiera. Sin proxy propio delante, hacerle caso es
    dejar que cada petición diga desde qué IP viene, y el límite deja de existir."""
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 0)
    peticion = _PeticionFalsa("10.0.0.1", reenviada="1.1.1.1, 2.2.2.2")
    assert ratelimit.ip_del_cliente(peticion) == "10.0.0.1"


def test_con_un_proxy_se_lee_el_ultimo_salto(monkeypatch):
    """Con un proxy propio, el último valor de la lista es el que ese proxy escribió: los
    anteriores los puede haber puesto el cliente."""
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    peticion = _PeticionFalsa("10.0.0.1", reenviada="9.9.9.9, 203.0.113.7")
    assert ratelimit.ip_del_cliente(peticion) == "203.0.113.7"


def test_cabecera_mas_corta_de_lo_declarado_cae_a_la_conexion(monkeypatch):
    """Si llegan menos saltos de los que debería haber, la petición no ha pasado por donde
    se cree: mejor contarla contra la conexión que contra un valor inventado."""
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 2)
    peticion = _PeticionFalsa("10.0.0.1", reenviada="203.0.113.7")
    assert ratelimit.ip_del_cliente(peticion) == "10.0.0.1"


def test_sin_cliente_no_revienta(monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 0)
    assert ratelimit.ip_del_cliente(_PeticionFalsa(None)) == "desconocida"


# --- A través de la API ---


def test_el_login_se_agota_y_devuelve_429_con_retry_after(client, session, limitador):
    crear_usuario(session, email="alguien@ejemplo.es", username="alguien")
    fallido = {"identificador": "alguien@ejemplo.es", "password": "no-es-la-buena-123"}

    for _ in range(ratelimit.REGLAS["login"].peticiones):
        assert client.post(f"{API}/auth/login", json=fallido).status_code == 401

    respuesta = client.post(f"{API}/auth/login", json=fallido)
    assert respuesta.status_code == 429
    assert respuesta.json()["code"] == "demasiados_intentos"
    assert int(respuesta.headers["retry-after"]) >= 1


def test_agotar_el_login_no_deja_fuera_a_la_persona_de_verdad(
    client, session, limitador, monkeypatch
):
    """El contador es por IP a propósito. Si fuese por cuenta, fallar diez veces la
    contraseña de otro le cerraría la puerta a su dueño, que es un ataque, no una defensa.
    """
    # Con un salto declarado, cada petición del test puede decir desde qué IP llega y se
    # pueden simular dos personas distintas contra el mismo servidor.
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    crear_usuario(session, email="victima@ejemplo.es", username="victima")
    atacante = {"x-forwarded-for": "203.0.113.1"}
    duena = {"x-forwarded-for": "203.0.113.2"}

    for _ in range(ratelimit.REGLAS["login"].peticiones):
        client.post(
            f"{API}/auth/login",
            json={"identificador": "victima@ejemplo.es", "password": "no-es-la-buena-123"},
            headers=atacante,
        )
    # El atacante sí se queda fuera.
    assert (
        client.post(
            f"{API}/auth/login",
            json={"identificador": "victima@ejemplo.es", "password": PASSWORD_DE_PRUEBA},
            headers=atacante,
        ).status_code
        == 429
    )
    # Y la dueña de la cuenta entra sin enterarse de nada.
    assert (
        client.post(
            f"{API}/auth/login",
            json={"identificador": "victima@ejemplo.es", "password": PASSWORD_DE_PRUEBA},
            headers=duena,
        ).status_code
        == 200
    )


def test_los_correos_se_racionan_por_direccion_aunque_cambie_la_ip(
    client, session, limitador, monkeypatch
):
    """Contar solo por IP dejaría que una botnet llenase un buzón ajeno de correos de
    Kaizu: cada máquina gastaría su propio cupo. Este es el único endpoint donde el límite
    mira también a quién va dirigido el mensaje."""
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    crear_usuario(session, email="objetivo@ejemplo.es", username="objetivo")

    for i in range(ratelimit.REGLAS["forgot_password"].peticiones):
        assert (
            client.post(
                f"{API}/auth/forgot-password",
                json={"email": "objetivo@ejemplo.es"},
                headers={"x-forwarded-for": f"203.0.113.{i}"},
            ).status_code
            == 200
        )

    # Máquina nueva, cupo por IP intacto: lo que corta es el de la dirección.
    respuesta = client.post(
        f"{API}/auth/forgot-password",
        json={"email": "objetivo@ejemplo.es"},
        headers={"x-forwarded-for": "203.0.113.200"},
    )
    assert respuesta.status_code == 429
    assert respuesta.json()["code"] == "demasiadas_peticiones"

    # Y otro buzón sigue pudiendo pedir el suyo: no se ha bloqueado el endpoint entero.
    assert (
        client.post(
            f"{API}/auth/forgot-password",
            json={"email": "otra@ejemplo.es"},
            headers={"x-forwarded-for": "203.0.113.201"},
        ).status_code
        == 200
    )


def test_el_correo_se_normaliza_antes_de_contar(client, session, limitador):
    """`Objetivo@Ejemplo.ES` y `objetivo@ejemplo.es` son el mismo buzón; contarlos aparte
    multiplicaría el límite por cada forma de escribirlo."""
    for _ in range(ratelimit.REGLAS["forgot_password"].peticiones):
        client.post(f"{API}/auth/forgot-password", json={"email": "objetivo@ejemplo.es"})

    respuesta = client.post(f"{API}/auth/forgot-password", json={"email": "Objetivo@Ejemplo.ES"})
    assert respuesta.status_code == 429


def test_el_health_no_cuenta_contra_el_techo(client, limitador):
    """El balanceador pregunta cada pocos segundos. Un 429 ahí no protege de nada: apaga
    la aplicación."""
    for _ in range(ratelimit.REGLAS["global"].peticiones + 5):
        assert client.get("/health").status_code == 200
