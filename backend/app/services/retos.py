"""Retos entre amigos: un hábito, un plazo y un rival (Fase 3, tarea 4).

Se invita con enlace, como al compañero y al clan, y por la misma razón: no hay directorio
de gente a la que retar, así que nadie puede recibir un reto de un desconocido.

**Cada uno compite con su propio hábito.** El retador elige el suyo al crear el reto y el
retado el suyo al aceptar. Compartir un hábito obligaría a decidir cuál de los dos manda,
y el criterio de éxito —"30 minutos corriendo"— es de quien lo escribió.

**El progreso se cuenta al leer.** Los días cumplidos salen de contar `habit_log` dentro
del rango del reto; retirar una evidencia lo descuenta solo. Es el mismo criterio que las
ligas y por el mismo motivo: un contador incremental habría que corregirlo desde el jurado
y desde moderación, y el primero que se olvidara daría por ganado un reto con evidencia
que ya no existe.

**Las fechas se fijan al aceptar.** Un reto que empezara a contar mientras la invitación
duerme en un chat regalaría días a quien la mandó.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlmodel import Session, col, func, or_, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.security import generate_opaque_token, hash_token
from app.core.time import local_tomorrow
from app.db.types import utcnow
from app.models.challenge import Challenge
from app.models.enums import ChallengeStatus, EvidenceType, LogStatus
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)


# --- Consultas ---


def activos_de(session: Session, user: User) -> list[Challenge]:
    return list(
        session.exec(
            select(Challenge)
            .where(
                Challenge.estado == ChallengeStatus.ACTIVO,
                or_(Challenge.retador_id == user.id, Challenge.retado_id == user.id),
            )
            .order_by(col(Challenge.aceptado_en).desc())
        )
    )


def historial(session: Session, user: User, limite: int = 20) -> list[Challenge]:
    return list(
        session.exec(
            select(Challenge)
            .where(
                Challenge.estado == ChallengeStatus.TERMINADO,
                or_(Challenge.retador_id == user.id, Challenge.retado_id == user.id),
            )
            .order_by(col(Challenge.cerrado_en).desc())
            .limit(limite)
        )
    )


def invitacion_abierta(session: Session, user: User) -> Challenge | None:
    return session.exec(
        select(Challenge)
        .where(
            Challenge.retador_id == user.id,
            Challenge.estado == ChallengeStatus.PENDIENTE,
        )
        .order_by(col(Challenge.creado_en).desc())
    ).first()


def dias_cumplidos(session: Session, reto: Challenge, user_id: int) -> int:
    """Días con evidencia no rechazada dentro del rango del reto.

    Cuenta lo mismo que cuenta el juego: `cuenta_como_cumplido` da por bueno todo lo que no
    esté rechazado, revisión del jurado incluida. Si el jurado la rechaza después, esta
    consulta deja de contarla sin que nadie tenga que avisar.
    """
    habito_id = reto.habito_de(user_id)
    if habito_id is None or reto.inicio is None or reto.fin is None:
        return 0

    total = session.exec(
        select(func.count())
        .select_from(HabitLog)
        .where(
            HabitLog.habit_id == habito_id,
            HabitLog.estado != LogStatus.RECHAZADO,
            col(HabitLog.fecha_local) >= reto.inicio,
            col(HabitLog.fecha_local) <= reto.fin,
        )
    ).one()
    return int(total)


# --- Ciclo de vida ---


def crear(
    session: Session, user: User, habito: Habit, titulo: str, dias: int
) -> tuple[Challenge, str]:
    """Crea el reto y devuelve el código en claro, que solo existe aquí."""
    if len(activos_de(session, user)) >= game.CHALLENGE_MAX_ACTIVOS:
        raise ConflictError(
            "Ya tienes un reto en marcha. Termínalo antes de empezar otro.",
            code="reto_en_curso",
        )
    if not game.CHALLENGE_MIN_DAYS <= dias <= game.CHALLENGE_MAX_DAYS:
        raise BadRequestError(
            f"Un reto dura entre {game.CHALLENGE_MIN_DAYS} y {game.CHALLENGE_MAX_DAYS} días",
            code="duracion_invalida",
        )
    _exigir_habito_propio(user, habito)
    _exigir_demostrable(habito)

    # Una invitación viva por persona, igual que con el compañero: dos enlaces en
    # circulación significan que dos personas pueden aceptar y una se lleva un error.
    anterior = invitacion_abierta(session, user)
    if anterior is not None:
        anterior.estado = ChallengeStatus.CANCELADO
        anterior.cerrado_en = utcnow()
        session.add(anterior)

    codigo = generate_opaque_token()
    reto = Challenge(
        retador_id=user.id,
        habito_retador_id=habito.id,
        titulo=titulo.strip(),
        dias=dias,
        codigo_hash=hash_token(codigo),
    )
    session.add(reto)
    session.commit()
    session.refresh(reto)

    capture(Event.CHALLENGE_CREATED, str(user.id), {"dias": dias})
    return reto, codigo


def previsualizar(session: Session, codigo: str) -> tuple[Challenge, User]:
    reto = _buscar(session, codigo)
    retador = session.get(User, reto.retador_id)
    if retador is None:
        raise NotFoundError("Este reto ya no existe", code="reto_invalido")
    return reto, retador


def aceptar(session: Session, user: User, codigo: str, habito: Habit) -> Challenge:
    """Entra en el reto con el hábito elegido y arranca el plazo."""
    reto = _buscar(session, codigo)

    if reto.retador_id == user.id:
        raise ConflictError("No puedes retarte a ti mismo", code="reto_propio")
    if len(activos_de(session, user)) >= game.CHALLENGE_MAX_ACTIVOS:
        raise ConflictError("Ya tienes un reto en marcha", code="reto_en_curso")
    _exigir_habito_propio(user, habito)
    _exigir_demostrable(habito)

    retador = session.get(User, reto.retador_id)
    if retador is None:
        raise NotFoundError("Este reto ya no existe", code="reto_invalido")

    # El plazo se cuenta en el día local de quien acepta. Alguien tiene que poner el
    # calendario, y hacerlo con el del retador dejaría al otro empezando "ayer" si vive
    # unas horas por detrás.
    #
    # Y empieza mañana, no hoy (ADR-042): hoy el retador puede tener ya registrado su
    # hábito de antes de que existiera el reto, quien acepta a las once de la noche tiene
    # un primer día perdido, y un hábito elegido hoy no cuenta hasta mañana.
    inicio = local_tomorrow(user.timezone)
    reto.retado_id = user.id
    reto.habito_retado_id = habito.id
    reto.estado = ChallengeStatus.ACTIVO
    reto.inicio = inicio
    reto.fin = inicio + timedelta(days=reto.dias - 1)
    reto.aceptado_en = utcnow()
    session.add(reto)
    session.commit()
    session.refresh(reto)

    notifications.reto_aceptado(session, retador, user, reto)
    capture(Event.CHALLENGE_ACCEPTED, str(user.id))
    return reto


def cancelar(session: Session, user: User) -> None:
    """Retira la invitación que aún no ha aceptado nadie."""
    reto = invitacion_abierta(session, user)
    if reto is None:
        raise NotFoundError("No tienes ningún reto abierto", code="sin_reto")
    reto.estado = ChallengeStatus.CANCELADO
    reto.cerrado_en = utcnow()
    session.add(reto)
    session.commit()


def abandonar(session: Session, user: User, reto: Challenge) -> None:
    """Salirse de un reto en curso. Lo pierde quien se va.

    No hace falta permiso del otro —igual que para dejar la pareja—, pero tampoco es
    gratis: quien abandona pierde, porque si abandonar quedara en empate sería la salida
    obvia de todo el que va perdiendo.
    """
    if not reto.en_curso:
        raise ConflictError("Ese reto ya no está en marcha", code="reto_no_activo")
    rival_id = reto.rival_de(user.id)
    if rival_id is None:
        raise NotFoundError("Ese reto no es tuyo", code="reto_no_encontrado")

    reto.estado = ChallengeStatus.TERMINADO
    reto.cerrado_en = utcnow()
    reto.ganador_id = rival_id
    session.add(reto)
    session.commit()

    rival = session.get(User, rival_id)
    if rival is not None:
        notifications.reto_terminado(session, rival, reto, gano=True)
    notifications.reto_terminado(session, user, reto, gano=False)


# --- Cierre ---


def cerrar_vencidos(session: Session, hoy: date | None = None) -> int:
    """Cierra los retos cuyo plazo terminó y decide quién ganó. La ejecuta el worker.

    El empate es un resultado normal: dos personas que cumplen los veinte días han hecho
    las dos lo que se propusieron, y declarar a una ganadora por un criterio de desempate
    inventado convertiría el reto en una lotería.
    """
    hoy = hoy or utcnow().date()
    # `hoy` es UTC y `fin` es un día local de cada participante. A las 00:00 UTC del día
    # siguiente a `fin`, en Ciudad de México quedan diez horas de ese último día, y lo
    # que registrase en ellas no entraba en un resultado ya decidido. Con un día de margen
    # el último día ha terminado en cualquier huso, UTC−12 incluido: el resultado llega
    # unas horas más tarde, pero llega completo.
    vencidos = session.exec(
        select(Challenge).where(
            Challenge.estado == ChallengeStatus.ACTIVO,
            col(Challenge.fin) < hoy - timedelta(days=1),
        )
    ).all()

    for reto in vencidos:
        _cerrar(session, reto)

    if vencidos:
        logger.info("Retos cerrados", extra={"retos": len(vencidos)})
    return len(vencidos)


def _cerrar(session: Session, reto: Challenge) -> Challenge:
    del_retador = dias_cumplidos(session, reto, reto.retador_id)
    del_retado = dias_cumplidos(session, reto, reto.retado_id) if reto.retado_id else 0

    ganador_id: int | None = None
    if del_retador > del_retado:
        ganador_id = reto.retador_id
    elif del_retado > del_retador:
        ganador_id = reto.retado_id

    reto.estado = ChallengeStatus.TERMINADO
    reto.cerrado_en = utcnow()
    reto.ganador_id = ganador_id
    session.add(reto)
    session.commit()
    session.refresh(reto)

    for user_id in (reto.retador_id, reto.retado_id):
        if user_id is None:
            continue
        persona = session.get(User, user_id)
        if persona is not None:
            notifications.reto_terminado(
                session, persona, reto, gano=(ganador_id == user_id), empate=ganador_id is None
            )

    from app.services import logros as logros_service

    for persona_id in (reto.retador_id, reto.retado_id):
        persona = session.get(User, persona_id) if persona_id else None
        if persona is not None:
            logros_service.evaluar_silencioso(session, persona)

    capture(
        Event.CHALLENGE_FINISHED,
        str(reto.retador_id),
        {"empate": ganador_id is None, "dias": reto.dias},
    )
    return reto


# --- Internos ---


def _exigir_demostrable(habito: Habit) -> None:
    """Un reto no se juega con un hábito que se marca sin prueba (ADR-028).

    El reto compara días cumplidos entre dos personas, y una casilla que nadie puede
    contrastar convierte la competición en un concurso de pulsar un botón. Es el único
    sitio del producto donde el modo sin evidencia está prohibido, y es justo el que lo
    necesita: aquí lo que se registra afecta al resultado de otra persona.
    """
    if habito.tipo_evidencia is EvidenceType.CHECKBOX:
        raise ConflictError(
            "Un reto necesita un hábito que se demuestre: elige otro.",
            code="habito_sin_evidencia",
        )


def _exigir_habito_propio(user: User, habito: Habit) -> None:
    if habito.user_id != user.id:
        raise NotFoundError("Ese hábito no existe", code="habito_no_encontrado")
    if habito.archivado:
        raise ConflictError("Ese hábito está archivado", code="habito_archivado")


def _buscar(session: Session, codigo: str) -> Challenge:
    reto = session.exec(
        select(Challenge).where(Challenge.codigo_hash == hash_token(codigo))
    ).first()
    caducado = reto is not None and reto.creado_en < utcnow() - timedelta(
        hours=game.CHALLENGE_INVITE_TTL_HOURS
    )
    # El mismo error para "no existe", "caducado" y "ya aceptado": distinguirlos permitiría
    # comprobar qué códigos han existido alguna vez.
    if reto is None or reto.estado is not ChallengeStatus.PENDIENTE or caducado:
        raise NotFoundError("Este reto no existe o ya no vale", code="reto_invalido")
    return reto


def get_reto(session: Session, user: User, reto_id: int) -> Challenge:
    reto = session.get(Challenge, reto_id)
    if reto is None or (reto.rival_de(user.id) is None and reto.retador_id != user.id):
        raise NotFoundError("Ese reto no existe", code="reto_no_encontrado")
    return reto
