"""Genera el par de claves VAPID para las notificaciones push.

Uso: `python -m app.push_keys` (o `make push-keys`). Imprime las dos líneas que van al
`.env`; no las escribe por su cuenta porque la privada es un secreto y decidir dónde vive
un secreto no es trabajo de un script.

**Rotar estas claves invalida todas las suscripciones vivas**: cada navegador tendría que
volver a pedir permiso, y quien no vuelva a entrar deja de recibir avisos para siempre.
Se generan una vez por entorno y se guardan como cualquier otro secreto.
"""

from __future__ import annotations

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def _b64(datos: bytes) -> str:
    """base64url sin relleno, que es lo que espera el protocolo Web Push."""
    return base64.urlsafe_b64encode(datos).decode().rstrip("=")


def generar() -> tuple[str, str]:
    """Devuelve (pública, privada) en el formato que consumen el navegador y pywebpush."""
    clave = ec.generate_private_key(ec.SECP256R1())

    publica = clave.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    # `private_numbers()` y no `private_value()`: la clave privada de curva elíptica
    # expone su escalar por ahí, y el atajo directo no existe en cryptography moderna.
    privada = clave.private_numbers().private_value.to_bytes(32, "big")
    return _b64(publica), _b64(privada)


def main() -> None:
    publica, privada = generar()
    print("# Claves VAPID para notificaciones push. La privada es un secreto.")
    print(f"VAPID_PUBLIC_KEY={publica}")
    print(f"VAPID_PRIVATE_KEY={privada}")


if __name__ == "__main__":
    main()
