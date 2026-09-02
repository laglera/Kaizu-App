"""Genera la clave con la que se cifran las credenciales de las integraciones.

Uso: `python -m app.integration_keys` (o `make integration-key`). Imprime la línea que va
al `.env`; no la escribe por su cuenta porque decidir dónde vive un secreto no es trabajo
de un script.

**Rotarla deja ilegibles los tokens ya guardados**: quien tuviera Strava conectado tendrá
que volver a conectarlo. Se genera una vez por entorno y se guarda como cualquier otro
secreto.
"""

from __future__ import annotations

from app.core.crypto import generar_clave


def main() -> None:
    print("# Cifra los tokens de OAuth de las integraciones. Es un secreto.")
    print(f"INTEGRATIONS_SECRET_KEY={generar_clave()}")


if __name__ == "__main__":
    main()
