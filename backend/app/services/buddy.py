"""Compañero: invitar, aceptar, ver su día y aplaudir (DECISIONS.md §5).

Una relación 1:1 y por invitación con enlace, no un buscador de gente. La diferencia
importa: un directorio donde cualquiera te puede emparejar convierte la pieza social en
una superficie de acoso, y aquí lo que se comparte son fotos personales. El enlace lo
genera quien invita y lo entrega por donde quiera; sin él no hay forma de emparejarse.

**Qué ve el compañero**: los hábitos de hoy del otro, si los ha cumplido, la evidencia y
su racha, nivel y HP. **Qué no ve**: el email, la fecha de nacimiento ni el histórico. La
frontera la marca `UserPublic`, que existe desde la Fase 1 precisamente para esto.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlmodel import Session, col, or_, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.config import settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import generate_opaque_token, hash_token
from app.core.time import local_today
from app.db.types import utcnow
from app.models.buddy import Buddy
from app.models.enums import BuddyStatus
from app.models.habit_log import HabitLog
from app.models.user import User
from app.services import notifications, reacciones

logger = logging.getLogger(__name__)


# --- Consultas ---


def relacion_activa(session: Session, user: User) -> Buddy | None:
    return session.exec(
        select(Buddy).where(
            Buddy.estado == BuddyStatus.ACEPTADA,
            or_(Buddy.solicitante_id == user.id, Buddy.invitado_id == user.id),
        )
    ).first()


def companero_actual(session: Session, user: User) -> User | None:
    relacion = relacion_activa(session, user)
    if relacion is None:
        return None
    otro_id = relacion.pareja_de(user.id)
    return session.get(User, otro_id) if otro_id else None


def invitacion_pendiente(session: Session, user: User) -> Buddy | None:
    """Invitación que este usuario ha emitido y sigue viva."""
    ahora = utcnow()
    return session.exec(
        select(Buddy)
        .where(
            Buddy.solicitante_id == user.id,
            Buddy.estado == BuddyStatus.PENDIENTE,
            col(Buddy.expira_en) > ahora,
        )
        .order_by(col(Buddy.creada_en).desc())
    ).first()


def historial(session: Session, user: User) -> list[Buddy]:
    return list(
        session.exec(
            select(Buddy)
            .where(or_(Buddy.solicitante_id == user.id, Buddy.invitado_id == user.id))
            .order_by(col(Buddy.creada_en).desc())
        )
    )


# --- Invitación ---


def invitar(session: Session, user: User) -> tuple[Buddy, str]:
    """Crea una invitación y devuelve el código en claro, que solo existe aquí.

    Igual que con los tokens de sesión, en la base de datos queda su SHA-256: quien lea
    una copia de la base de datos no puede emparejarse con nadie. El código viaja al
    frontend una sola vez, dentro del enlace que el usuario comparte.
    """
    if relacion_activa(session, user) is not None:
        raise ConflictError(
            "Ya tienes compañero. En esta fase la pareja es de dos; "
            "los clanes llegan más adelante.",
            code="ya_tiene_companero",
        )

    # Una invitación viva por persona: varias en circulación significan que dos personas
    # distintas pueden aceptar el mismo día y una de las dos se lleva un error sin
    # entender por qué.
    anterior = invitacion_pendiente(session, user)
    if anterior is not None:
        anterior.estado = BuddyStatus.TERMINADA
        anterior.terminada_en = utcnow()
        anterior.terminada_por_id = user.id
        session.add(anterior)

    codigo = generate_opaque_token()
    invitacion = Buddy(
        solicitante_id=user.id,
        codigo_hash=hash_token(codigo),
        expira_en=utcnow() + timedelta(hours=settings.BUDDY_INVITE_TTL_HOURS),
    )
    session.add(invitacion)
    session.commit()
    session.refresh(invitacion)

    capture(Event.BUDDY_INVITED, str(user.id))
    return invitacion, codigo


def cancelar_invitacion(session: Session, user: User) -> None:
    invitacion = invitacion_pendiente(session, user)
    if invitacion is None:
        raise NotFoundError("No tienes ninguna invitación abierta", code="sin_invitacion")
    invitacion.estado = BuddyStatus.TERMINADA
    invitacion.terminada_en = utcnow()
    invitacion.terminada_por_id = user.id
    session.add(invitacion)
    session.commit()


def previsualizar(session: Session, codigo: str) -> tuple[User, Buddy]:
    """Quién invita y hasta cuándo, antes de aceptar. Es la pantalla que abre el enlace."""
    invitacion = _buscar_invitacion(session, codigo)
    solicitante = session.get(User, invitacion.solicitante_id)
    if solicitante is None:
        raise NotFoundError("Esta invitación ya no es válida", code="invitacion_invalida")
    return solicitante, invitacion


def aceptar(session: Session, user: User, codigo: str) -> Buddy:
    invitacion = _buscar_invitacion(session, codigo)

    if invitacion.solicitante_id == user.id:
        raise ConflictError("No puedes ser tu propio compañero", code="companero_propio")
    if relacion_activa(session, user) is not None:
        raise ConflictError("Ya tienes compañero", code="ya_tiene_companero")

    solicitante = session.get(User, invitacion.solicitante_id)
    if solicitante is None:
        raise NotFoundError("Esta invitación ya no es válida", code="invitacion_invalida")
    # Puede haber emparejado con otra persona entre que generó el enlace y este momento.
    if relacion_activa(session, solicitante) is not None:
        raise ConflictError("Quien te invitó ya tiene compañero", code="solicitante_ya_emparejado")

    invitacion.invitado_id = user.id
    invitacion.estado = BuddyStatus.ACEPTADA
    invitacion.aceptada_en = utcnow()
    session.add(invitacion)
    session.commit()
    session.refresh(invitacion)

    notifications.buddy_aceptado(session, solicitante, user)
    capture(Event.BUDDY_ACCEPTED, str(user.id))
    return invitacion


def terminar(session: Session, user: User) -> None:
    """Deshacer la pareja. Cualquiera de los dos puede, sin permiso del otro.

    Es una relación en la que se comparten fotos personales: exigir acuerdo mutuo para
    salir convertiría la función en una trampa.
    """
    relacion = relacion_activa(session, user)
    if relacion is None:
        raise NotFoundError("No tienes compañero", code="sin_companero")
    relacion.estado = BuddyStatus.TERMINADA
    relacion.terminada_en = utcnow()
    relacion.terminada_por_id = user.id
    session.add(relacion)
    session.commit()


def _buscar_invitacion(session: Session, codigo: str) -> Buddy:
    invitacion = session.exec(select(Buddy).where(Buddy.codigo_hash == hash_token(codigo))).first()
    # Mismo error para "no existe" y "caducada": distinguirlos permitiría comprobar qué
    # códigos han existido alguna vez.
    if invitacion is None or not invitacion.esta_vigente():
        raise NotFoundError("Esta invitación no existe o ha caducado", code="invitacion_invalida")
    return invitacion


# --- Reacciones ---


def exigir_companeros(session: Session, user: User, otro: User) -> None:
    """Nadie ve ni reacciona a la evidencia de quien no es su compañero.

    La comprobación está en el servicio y no en el router porque la responden dos
    endpoints distintos —ver el día y aplaudir— y una de las dos acabaría olvidándola.
    """
    companero = companero_actual(session, user)
    if companero is None or companero.id != otro.id:
        raise ForbiddenError("Solo puedes ver el día de tu compañero", code="no_es_companero")


def aplaudir(session: Session, user: User, log: HabitLog) -> int:
    """Aplaude una evidencia del compañero. Devuelve el total de aplausos.

    La comprobación de que son compañeros se queda aquí; escribir la reacción es de
    `reacciones`, que comparte con el clan (Fase 3).
    """
    autor = session.get(User, log.user_id)
    if autor is None:
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado")
    exigir_companeros(session, user, autor)
    return reacciones.aplaudir(session, user, log, autor)


def quitar_aplauso(session: Session, user: User, log: HabitLog) -> int:
    return reacciones.quitar_aplauso(session, user, log)


def por_empezar(session: Session, companero: User, dia: date) -> tuple[int, date | None]:
    """Cuántos hábitos activos tiene y cuándo empieza a contar el primero que aún no cuenta.

    Es lo que explica un día sin hábitos que ver: no es lo mismo no haber elegido ninguno
    que haberlos elegido hoy —un hábito cuenta desde el día siguiente— o tener el día
    libre. Sin distinguirlo, la pantalla dice «no le toca» de quien acaba de empezar.
    """
    from app.services import habits as habits_service

    activos = [h for h in habits_service.listar(session, companero) if h.activo]
    inicios = [h.activo_desde for h in activos if h.activo_desde and h.activo_desde > dia]
    return len(activos), min(inicios, default=None)


def dia_del_companero(session: Session, user: User, dia: date | None = None):
    """Los hábitos de hoy del compañero con su estado. La pantalla entera en una llamada."""
    from app.services import logs as logs_service

    companero = companero_actual(session, user)
    if companero is None:
        raise NotFoundError("No tienes compañero", code="sin_companero")
    # El día es el *suyo*: si vive en otro huso, su "hoy" no es el nuestro, y enseñarle a
    # alguien el día equivocado del otro hace que la pantalla parezca rota.
    dia = dia or local_today(companero.timezone)
    habitos = logs_service.habitos_del_dia(session, companero, dia)
    logs = logs_service.logs_del_dia(session, companero, dia)
    return companero, dia, habitos, logs
