"""Envío de notificaciones push (Fase 3, tarea 7).

Web Push con VAPID: el estándar del navegador. No hay servicio contratado detrás, ni
cuenta, ni factura; el servidor firma el aviso con su clave y el servicio de push del
navegador —el de Google, el de Mozilla, el de Apple— lo entrega sin poder leerlo, porque
va cifrado con las claves que el propio navegador dio al suscribirse.

**Inerte sin claves.** Sin `VAPID_PRIVATE_KEY` no se envía nada y la aplicación funciona
igual, exactamente como Sentry sin DSN: el aviso in-app se crea siempre y el push es un
extra que puede no estar configurado.

**No todo aviso merece un push.** Un clan de seis personas con cinco hábitos genera
decenas de notificaciones al día; empujarlas todas al bolsillo de alguien es la forma más
rápida de que desactive los avisos y deje de enterarse también de lo que sí importa. La
lista de tipos empujables es corta y explícita, y ampliarla debería costar una discusión.

**Un endpoint muerto se borra.** Cuando el servicio de push responde 404 o 410, esa
suscripción ya no existe —el navegador se desinstaló, alguien limpió los datos del
sitio— y guardarla solo produce fallos cada vez que se registra un hábito.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlmodel import Session, select

from app.core.config import settings
from app.db.types import utcnow
from app.models.enums import NotificationType
from app.models.push import PushSubscription
from app.models.user import User

logger = logging.getLogger(__name__)


# Lo que interrumpe a alguien en su día. El criterio es "¿esto pierde valor si se lee
# dentro de tres horas?": el recordatorio de un hábito pendiente sí, porque el día se
# cierra a las cuatro de la mañana; que alguien te haya aplaudido, no.
EMPUJABLES: frozenset[NotificationType] = frozenset(
    {
        NotificationType.HABITO_PENDIENTE,
        NotificationType.CUENTA_BLOQUEADA,
        NotificationType.RACHA_ROTA,
        NotificationType.EVIDENCIA_RECHAZADA,
        NotificationType.JURADO_PENDIENTE,
        NotificationType.RETO_ACEPTADO,
        NotificationType.RETO_TERMINADO,
        NotificationType.TEMPORADA_CERRADA,
        # El aviso de que una integración dejó de funcionar sí interrumpe: mientras no
        # se reconecte, la persona cree que sus hábitos se verifican solos y no.
        NotificationType.INTEGRACION_CADUCADA,
    }
)


def activo() -> bool:
    return bool(settings.VAPID_PRIVATE_KEY and settings.VAPID_PUBLIC_KEY)


# --- Suscripciones ---


def suscribir(
    session: Session, user: User, endpoint: str, p256dh: str, auth: str
) -> PushSubscription:
    """Registra este navegador. Idempotente por endpoint.

    Si el endpoint ya existía se reasigna al usuario actual en vez de duplicarse: en un
    navegador compartido donde entra otra persona, el endpoint es el mismo, y dejarlo
    apuntando al dueño anterior le mandaría a este los avisos de aquella.
    """
    existente = session.exec(
        select(PushSubscription).where(PushSubscription.endpoint == endpoint)
    ).first()

    if existente is not None:
        existente.user_id = user.id
        existente.p256dh = p256dh
        existente.auth = auth
        session.add(existente)
        session.commit()
        session.refresh(existente)
        return existente

    suscripcion = PushSubscription(user_id=user.id, endpoint=endpoint, p256dh=p256dh, auth=auth)
    session.add(suscripcion)
    session.commit()
    session.refresh(suscripcion)
    return suscripcion


def desuscribir(session: Session, user: User, endpoint: str) -> None:
    suscripcion = session.exec(
        select(PushSubscription).where(
            PushSubscription.endpoint == endpoint, PushSubscription.user_id == user.id
        )
    ).first()
    if suscripcion is not None:
        session.delete(suscripcion)
        session.commit()


def suscripciones_de(session: Session, user: User) -> list[PushSubscription]:
    return list(session.exec(select(PushSubscription).where(PushSubscription.user_id == user.id)))


# --- Envío ---


def enviar(
    session: Session,
    user: User,
    tipo: NotificationType,
    titulo: str,
    cuerpo: str,
    payload: dict[str, Any] | None = None,
) -> int:
    """Empuja el aviso a los navegadores de esta persona. Devuelve cuántos lo recibieron.

    Nunca lanza: igual que `capture()` con la analítica y `_crear` con los avisos in-app,
    un fallo aquí no puede tumbar la operación que provocó la notificación.
    """
    if not activo() or tipo not in EMPUJABLES:
        return 0

    suscripciones = suscripciones_de(session, user)
    if not suscripciones:
        return 0

    mensaje = json.dumps(
        {"titulo": titulo, "cuerpo": cuerpo, "url": url_de(tipo, payload)},
        ensure_ascii=False,
    )

    return sum(1 for s in suscripciones if _enviar_a(session, s, mensaje))


def _enviar_a(session: Session, suscripcion: PushSubscription, mensaje: str) -> bool:
    from pywebpush import WebPushException, webpush

    try:
        webpush(
            subscription_info={
                "endpoint": suscripcion.endpoint,
                "keys": {"p256dh": suscripcion.p256dh, "auth": suscripcion.auth},
            },
            data=mensaje,
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            vapid_claims={"sub": settings.VAPID_SUBJECT},
            timeout=10,
        )
    except WebPushException as error:
        estado = getattr(error.response, "status_code", None)
        if estado in (404, 410):
            # El navegador ya no existe. Borrarla es lo único que evita que la tabla se
            # llene de destinatarios muertos que fallan en cada envío.
            session.delete(suscripcion)
            session.commit()
            logger.info("Suscripción push retirada", extra={"estado": estado})
        else:
            logger.warning("Fallo al enviar push", extra={"estado": estado})
        return False
    except Exception:  # noqa: BLE001
        logger.exception("Fallo inesperado enviando push")
        return False

    suscripcion.ultimo_envio_en = utcnow()
    session.add(suscripcion)
    session.commit()
    return True


def url_de(tipo: NotificationType, payload: dict[str, Any] | None = None) -> str:
    """A dónde lleva el aviso al tocarlo.

    Un push que abre la portada obliga a buscar aquello de lo que avisaba, y para cuando se
    encuentra ya no se quería. Cada tipo va a la pantalla donde está el asunto.
    """
    destinos = {
        NotificationType.HABITO_PENDIENTE: "/dashboard",
        NotificationType.CUENTA_BLOQUEADA: "/bloqueado",
        NotificationType.RACHA_ROTA: "/dashboard",
        NotificationType.EVIDENCIA_RECHAZADA: "/notificaciones",
        NotificationType.JURADO_PENDIENTE: "/jurado",
        NotificationType.RETO_ACEPTADO: "/retos",
        NotificationType.INTEGRACION_CADUCADA: "/conexiones",
        NotificationType.RETO_TERMINADO: "/retos",
        NotificationType.TEMPORADA_CERRADA: "/liga",
    }
    return destinos.get(tipo, "/dashboard")
