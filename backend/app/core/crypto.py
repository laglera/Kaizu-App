"""Cifrado simétrico de credenciales de terceros.

Lo usa una sola cosa: los tokens de OAuth de las integraciones (Fase 4, tarea 2). Un
`access_token` de Strava abre el historial deportivo completo de una persona —dónde corre,
a qué hora y con qué frecuencia—, y eso es dato de salud y de localización a la vez. Una
copia de la base de datos con esa columna en claro es una fuga que no necesita ni tocar la
aplicación.

**Fernet** (AES-128-CBC + HMAC, de `cryptography`): autenticado, con rotación de clave
prevista y sin margen para elegir mal un modo de cifrado.

**Sin `INTEGRATIONS_SECRET_KEY` no se cifra ni se descifra, y la integración queda
inerte**: exactamente igual que el push sin VAPID o Sentry sin DSN. Es preferible que
conectar Strava no aparezca a que aparezca y guarde los tokens en claro.

La clave se genera con `python -m app.integration_keys` y **no se rota a la ligera**: al
rotarla, lo cifrado con la anterior deja de poder leerse y cada usuario tiene que volver a
conectar su cuenta. Por eso es una variable propia y no se deriva de `JWT_SECRET_KEY`:
rotar el secreto de las sesiones —algo que sí se hace ante un incidente— no puede
llevarse por delante las conexiones de todo el mundo.
"""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class SinClaveDeCifradoError(RuntimeError):
    """No hay `INTEGRATIONS_SECRET_KEY` configurada."""


def disponible() -> bool:
    return bool(settings.INTEGRATIONS_SECRET_KEY)


@lru_cache
def _fernet() -> Fernet:
    if not disponible():
        raise SinClaveDeCifradoError(
            "Falta INTEGRATIONS_SECRET_KEY: sin ella no se pueden guardar credenciales."
        )
    # La clave de la variable de entorno puede ser cualquier cadena; Fernet exige 32 bytes
    # en base64 urlsafe. El SHA-256 normaliza sin obligar a nadie a pegar exactamente el
    # formato correcto en un `.env`, que es la clase de fricción que acaba en un secreto
    # débil escrito a mano.
    material = hashlib.sha256(settings.INTEGRATIONS_SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(material))


def cifrar(texto: str) -> str:
    return _fernet().encrypt(texto.encode("utf-8")).decode("ascii")


def descifrar(cifrado: str) -> str | None:
    """El texto original, o `None` si no se puede descifrar.

    Devuelve `None` en lugar de propagar porque el caso realista es que la clave se haya
    rotado: entonces la credencial guardada es ilegible y lo que corresponde es tratar la
    conexión como caducada y pedir que se rehaga, no que reviente la petición.
    """
    try:
        return _fernet().decrypt(cifrado.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, SinClaveDeCifradoError):
        return None


def generar_clave() -> str:
    """Una clave nueva, lista para pegar en el `.env`."""
    return Fernet.generate_key().decode("ascii")
