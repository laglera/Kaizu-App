"""Quién es premium hoy, y qué se le deja hacer de más (Fase 5).

El estado no se guarda: se calcula. La tabla `subscription` conserva lo que dice Stripe
—estado y hasta cuándo está pagado el periodo— y `es_premium` responde mirando el reloj.
Un booleano `user.es_premium` guardado sería correcto hasta la medianoche del último día
pagado y falso a partir de entonces sin que nadie lo tocara (ADR-019).

Este módulo no habla con Stripe. Lo que llega de la pasarela lo escribe
`services/facturacion.py`; aquí solo se lee.
"""

from __future__ import annotations

import logging

from sqlmodel import Session, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.errors import ForbiddenError
from app.core.premium import ANALITICA_DIAS_GRATIS
from app.db.types import utcnow
from app.models.enums import EstadoSuscripcion, TemaInterfaz
from app.models.subscription import Subscription
from app.models.user import User

logger = logging.getLogger(__name__)

# Los estados que conservan el acceso mientras el periodo siga pagado. `IMPAGADA` entra a
# propósito: el cobro de la renovación puede fallar por una tarjeta caducada y Stripe
# reintenta durante días. Cortar el acceso en el primer intento fallido trataría un
# descuido como una baja, y a quien no ha pedido irse no se le echa.
ESTADOS_CON_ACCESO = (EstadoSuscripcion.ACTIVA, EstadoSuscripcion.IMPAGADA)


def suscripcion_de(session: Session, user: User) -> Subscription | None:
    return session.exec(select(Subscription).where(Subscription.user_id == user.id)).first()


def es_premium(session: Session, user: User) -> bool:
    return activa(suscripcion_de(session, user))


def activa(suscripcion: Subscription | None) -> bool:
    """Si esa suscripción da acceso ahora mismo.

    Separada de `es_premium` para poder responderla con la fila ya cargada: las pantallas
    que enseñan la suscripción entera no tienen por qué volver a consultarla.
    """
    if suscripcion is None or suscripcion.periodo_fin is None:
        return False
    if suscripcion.estado not in ESTADOS_CON_ACCESO:
        return False
    return suscripcion.periodo_fin > utcnow()


def premium_ids(session: Session, user_ids: list[int]) -> set[int]:
    """Cuáles de esos usuarios son premium ahora, en una sola consulta.

    Existe por las listas —los miembros del clan, la clasificación—: preguntarlo persona a
    persona convertiría una pantalla de seis filas en siete consultas, y el distintivo no
    vale una regresión de rendimiento.
    """
    if not user_ids:
        return set()
    filas = session.exec(
        select(Subscription).where(
            Subscription.user_id.in_(user_ids),  # type: ignore[attr-defined]
            Subscription.estado.in_(ESTADOS_CON_ACCESO),  # type: ignore[attr-defined]
            Subscription.periodo_fin > utcnow(),  # type: ignore[operator]
        )
    ).all()
    return {fila.user_id for fila in filas}


def exigir_premium(session: Session, user: User, funcion: str) -> None:
    """Corta una función de pago. `funcion` es lo que se le dice a la persona.

    El código de error es siempre el mismo (`requiere_premium`) para que la interfaz pueda
    reaccionar igual en todas partes: enseñar la puerta, no un error rojo.
    """
    if not es_premium(session, user):
        raise ForbiddenError(funcion, code="requiere_premium")


# --- Analítica (Fase 4, tarea 3) ---


def ventana_permitida(session: Session, user: User, dias: int) -> None:
    """La analítica larga es de pago; la del mes es de todos.

    Se comprueba aquí y no en el router para que la exportación —que usa el mismo
    servicio— no herede la restricción por accidente: llevarse los datos propios es un
    derecho y no un extra (ADR-029).
    """
    if dias <= ANALITICA_DIAS_GRATIS:
        return
    if es_premium(session, user):
        return
    # Antes de cerrar la puerta, se apunta que alguien quiso pasar. Es la señal de demanda
    # más honesta del embudo: no "ha visto la oferta" sino "ha querido usar esto"
    # (Fase 5, tarea 4).
    capture(Event.PREMIUM_MURO, str(user.id), {"funcion": "analitica", "dias": dias})
    raise ForbiddenError(
        f"Sin premium puedes ver los últimos {ANALITICA_DIAS_GRATIS} días. "
        "Tus datos completos siguen siendo tuyos: descárgalos desde tu perfil.",
        code="requiere_premium",
    )


# --- Temas (Fase 5, beneficio) ---

# El tema que no se paga. Es el de siempre, y es el que se le devuelve a quien deja de ser
# premium: dejar la interfaz en un color que ya no le corresponde sería enseñarle todos
# los días lo que ha perdido.
TEMA_LIBRE = TemaInterfaz.KAIZU


def tema_efectivo(user: User, premium: bool) -> TemaInterfaz:
    """El tema que hay que pintar. No es siempre el guardado.

    Quien elige un tema y luego se da de baja conserva su elección en la fila —volver a
    suscribirse la recupera tal cual— pero ve el tema libre mientras no pague.
    """
    return user.tema if premium else TEMA_LIBRE


def cambiar_tema(session: Session, user: User, tema: TemaInterfaz) -> User:
    if tema is not TEMA_LIBRE:
        exigir_premium(session, user, "Los temas de color son parte de premium")
    user.tema = tema
    session.add(user)
    session.commit()
    session.refresh(user)
    logger.info("Tema cambiado", extra={"user_id": user.id, "tema": str(tema)})
    return user
