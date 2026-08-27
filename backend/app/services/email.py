"""Envío de correo transaccional.

Dos backends: `console` escribe el mensaje en el log y `smtp` lo envía de verdad. El de
consola no es un mock de test —es el backend de desarrollo—: permite recorrer entero el
flujo de verificación y de reset copiando el enlace de la terminal, sin depender de un
proveedor externo para trabajar en local.

Ningún fallo de envío interrumpe la operación que lo provocó: si el correo de
verificación no sale, la cuenta ya está creada y el usuario puede pedir otro.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str) -> bool:
    """Devuelve True si el mensaje salió. No lanza."""
    if settings.EMAIL_BACKEND == "console" or not settings.SMTP_HOST:
        # El cuerpo va dentro del mensaje y no en `extra`: el formateador de desarrollo
        # solo imprime el mensaje, y un backend de consola que no enseña el enlace no
        # sirve para lo único que se le pide.
        logger.info(
            "Correo (backend de consola)\n  Para:    %s\n  Asunto:  %s\n  ---\n%s  ---",
            to,
            subject,
            "".join(f"  {linea}\n" for linea in body.splitlines()),
            extra={"to": to, "subject": subject, "body": body},
        )
        return True
    try:
        mensaje = EmailMessage()
        mensaje["From"] = settings.EMAIL_FROM
        mensaje["To"] = to
        mensaje["Subject"] = subject
        mensaje.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(mensaje)
        return True
    except Exception:  # noqa: BLE001 — un correo perdido no puede tumbar el registro
        logger.warning("Fallo al enviar correo", extra={"to": to}, exc_info=True)
        return False


def _enlace(ruta: str, token: str) -> str:
    return f"{settings.FRONTEND_ORIGIN}{ruta}?token={quote(token)}"


def send_verification_email(to: str, nombre: str, token: str) -> bool:
    enlace = _enlace("/verificar-email", token)
    return send_email(
        to,
        "Confirma tu correo en Kaizu",
        f"Hola {nombre}:\n\n"
        f"Confirma tu correo para terminar de activar tu cuenta:\n{enlace}\n\n"
        f"El enlace caduca en {settings.EMAIL_VERIFICATION_TTL_HOURS} horas.\n"
        "Si no has creado ninguna cuenta en Kaizu, ignora este mensaje.\n",
    )


def send_password_reset_email(to: str, nombre: str, token: str) -> bool:
    enlace = _enlace("/restablecer-password", token)
    return send_email(
        to,
        "Restablece tu contraseña de Kaizu",
        f"Hola {nombre}:\n\n"
        f"Para elegir una contraseña nueva:\n{enlace}\n\n"
        f"El enlace caduca en {settings.PASSWORD_RESET_TTL_MINUTES} minutos y solo sirve una vez.\n"
        "Si no lo has pedido tú, no tienes que hacer nada: tu contraseña actual\n"
        "sigue siendo válida.\n",
    )
