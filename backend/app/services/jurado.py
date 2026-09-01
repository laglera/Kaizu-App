"""Validación por pares: el clan decide si la evidencia de sus miembros vale (Fase 3).

Es la pieza de mayor riesgo de la fase, porque toca el estado del que cuelgan XP, HP y
racha. De ahí cada una de estas decisiones:

**Está apagado por defecto y se enciende por clan** (`Clan.jurado_activo`). La
autoaprobación sigue siendo el camino normal; un clan que quiera jugar con jurado lo
activa, y apagarlo devuelve el comportamiento anterior sin migrar nada ni reabrir lo ya
juzgado. Si el jurado resulta ser fricción en lugar de motivación, se apaga y ya está.

**El XP se otorga al subir, no al validar.** Lo contrario haría que el marcador de una
persona dependiera de a qué hora abren la app sus compañeros, y que el cierre de día
—que corre a las 4 de la madrugada— encontrara sin recompensa un trabajo ya hecho. La
evidencia pendiente cuenta como cumplida, igual que la que espera a un administrador
(`HabitLog.cuenta_como_cumplido`), y si el jurado la rechaza se revierte el XP como haría
la moderación.

**Deciden dos votos coincidentes, y a las 48 horas se aprueba sola.** Con un solo voto el
veredicto depende de quién abra antes la aplicación. Y sin caducidad, la evidencia de
quien tiene compañeros poco activos se quedaría en el limbo para siempre: castigar a
alguien por la inactividad ajena es lo único del sistema sobre lo que no puede hacer nada.

**El autor no vota su propia evidencia y nunca sabe quién votó qué.** Lo primero es
obvio; lo segundo evita que un veredicto se convierta en un asunto personal dentro de un
grupo de seis personas que se conocen.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlmodel import Session, col, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.db.types import utcnow
from app.models.clan import Clan
from app.models.enums import LogStatus, ModerationFlag, VotoJurado
from app.models.habit_log import HabitLog
from app.models.peer_vote import PeerVote
from app.models.user import User
from app.services import clanes as clanes_service
from app.services import notifications
from app.storage import client as storage

logger = logging.getLogger(__name__)


# --- Estado ---


def jurado_activo_para(session: Session, user: User) -> Clan | None:
    """El clan que juzga la evidencia de este usuario, si es que alguno lo hace."""
    clan = clanes_service.clan_de(session, user)
    if clan is None or not clan.jurado_activo:
        return None
    # Con dos personas el jurado es una sola, que es justo lo que `JURY_VOTES_TO_DECIDE`
    # evita. Por debajo de la masa crítica el clan sigue existiendo, pero no juzga.
    if clanes_service.contar_miembros(session, clan) < game.CLAN_MIN_MIEMBROS:
        return None
    return clan


def en_jurado(log: HabitLog) -> bool:
    return log.estado is LogStatus.EN_REVISION and log.motivo_revision is ModerationFlag.JURADO


def activar(session: Session, user: User, activo: bool) -> Clan:
    """Enciende o apaga el jurado del clan. Solo el líder.

    Apagarlo no reabre lo ya juzgado ni resuelve lo pendiente: eso lo hace la caducidad de
    48 horas. Reescribir veredictos al cambiar un interruptor sería peor que el limbo.
    """
    clan, _ = clanes_service.exigir_lider(session, user)
    if activo and clanes_service.contar_miembros(session, clan) < game.CLAN_MIN_MIEMBROS:
        raise ConflictError(
            f"El jurado necesita al menos {game.CLAN_MIN_MIEMBROS} personas en el clan",
            code="clan_pequeno",
        )
    clan.jurado_activo = activo
    session.add(clan)
    session.commit()
    session.refresh(clan)
    return clan


# --- Cola ---


def pendientes(session: Session, user: User, limite: int = 50) -> list[HabitLog]:
    """Evidencia del clan que espera el voto de esta persona, la más antigua primero.

    Excluye la suya y aquella en la que ya votó. El orden es el mismo criterio que la cola
    de moderación: atender por lo más reciente deja los casos viejos ahí para siempre.
    """
    clan = clanes_service.clan_de(session, user)
    if clan is None or not clan.jurado_activo:
        return []

    companeros = [u.id for u in clanes_service.usuarios_del_clan(session, clan) if u.id != user.id]
    if not companeros:
        return []

    ya_votados = select(PeerVote.habit_log_id).where(PeerVote.votante_id == user.id)
    return list(
        session.exec(
            select(HabitLog)
            .where(
                col(HabitLog.user_id).in_(companeros),
                HabitLog.estado == LogStatus.EN_REVISION,
                HabitLog.motivo_revision == ModerationFlag.JURADO,
                col(HabitLog.id).notin_(ya_votados),
            )
            .order_by(col(HabitLog.registrado_en))
            .limit(limite)
        )
    )


def get_log_juzgable(session: Session, user: User, log_id: int) -> HabitLog:
    """La evidencia que esta persona puede votar, o un 404.

    El mismo error para "no existe", "no es de tu clan" y "ya se resolvió": distinguirlos
    permitiría recorrer ids para saber qué evidencia existe en el sistema.
    """
    log = session.get(HabitLog, log_id)
    if log is None or not en_jurado(log):
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada")
    autor = session.get(User, log.user_id)
    if autor is None:
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada")
    try:
        clanes_service.exigir_mismo_clan(session, user, autor)
    except (ForbiddenError, NotFoundError) as error:
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada") from error
    return log


def recuento(session: Session, log: HabitLog) -> tuple[int, int]:
    """Votos a favor y en contra de una evidencia."""
    filas = session.exec(select(PeerVote).where(PeerVote.habit_log_id == log.id)).all()
    validos = sum(1 for v in filas if v.voto is VotoJurado.VALIDA)
    return validos, len(filas) - validos


# --- Voto ---


def votar(
    session: Session,
    user: User,
    log: HabitLog,
    voto: VotoJurado,
    motivo: str | None = None,
) -> HabitLog:
    """Emite un voto y resuelve la evidencia si ya hay veredicto."""
    if not en_jurado(log):
        raise ConflictError("Esta evidencia ya no está en manos del jurado", code="ya_resuelta")
    if log.user_id == user.id:
        raise ForbiddenError("No puedes votar tu propia evidencia", code="voto_propio")

    autor = session.get(User, log.user_id)
    if autor is None:
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada")
    clan = clanes_service.exigir_mismo_clan(session, user, autor)

    limpio = (motivo or "").strip() or None
    if voto is VotoJurado.NO_VALIDA and limpio is None:
        # Rechazar el trabajo de alguien sin decir por qué es la forma más rápida de que
        # el jurado se sienta un castigo en vez de una validación.
        raise ConflictError("Di por qué no la das por válida", code="motivo_obligatorio")

    ya = session.exec(
        select(PeerVote).where(PeerVote.habit_log_id == log.id, PeerVote.votante_id == user.id)
    ).first()
    if ya is not None:
        raise ConflictError("Ya votaste esta evidencia", code="voto_repetido")

    session.add(
        PeerVote(
            habit_log_id=log.id,
            votante_id=user.id,
            clan_id=clan.id,
            voto=voto,
            motivo=limpio,
        )
    )
    session.commit()
    session.refresh(log)

    capture(Event.JURY_VOTE, str(user.id), {"voto": str(voto)})
    return _resolver_si_hay_veredicto(session, log, autor)


def _resolver_si_hay_veredicto(session: Session, log: HabitLog, autor: User) -> HabitLog:
    validos, rechazos = recuento(session, log)
    if rechazos >= game.JURY_VOTES_TO_DECIDE:
        return _rechazar(session, log, autor)
    if validos >= game.JURY_VOTES_TO_DECIDE:
        return _aprobar(session, log, autor)
    return log


def _aprobar(session: Session, log: HabitLog, autor: User, por_caducidad: bool = False) -> HabitLog:
    """Da la evidencia por buena. El XP ya se otorgó al subirla; aquí solo se limpia el
    estado y se avisa al autor de que su clan la validó."""
    log.estado = LogStatus.APROBADO
    log.motivo_revision = ModerationFlag.NINGUNA
    log.moderado_en = utcnow()
    session.add(log)
    session.commit()
    session.refresh(log)

    if not por_caducidad:
        notifications.jurado_validada(session, autor, log.id)
    capture(Event.JURY_RESOLVED, str(autor.id), {"resultado": "aprobada", "auto": por_caducidad})
    return log


def _rechazar(session: Session, log: HabitLog, autor: User) -> HabitLog:
    """Retira la evidencia: revierte el XP, borra el objeto y avisa.

    Es la misma consecuencia que un rechazo de moderación, y por la misma razón **no baja
    de nivel**: el XP revertido ya impide que ese registro cuente hacia el siguiente, y
    quitarle un nivel a alguien convierte un veredicto en una razón para desinstalar.

    El motivo que ven es el que escribieron sus compañeros, sin decir quién. Un veredicto
    sin explicación dentro de un grupo de seis personas es una acusación anónima.
    """
    motivos = [
        v.motivo
        for v in session.exec(
            select(PeerVote).where(
                PeerVote.habit_log_id == log.id, PeerVote.voto == VotoJurado.NO_VALIDA
            )
        ).all()
        if v.motivo
    ]
    nota = " · ".join(motivos) if motivos else None

    if log.xp_otorgado:
        autor.xp_total = max(0, autor.xp_total - log.xp_otorgado)
        session.add(autor)

    log.estado = LogStatus.RECHAZADO
    log.moderado_en = utcnow()
    log.nota_moderacion = nota[:280] if nota else None
    log.xp_otorgado = 0

    if log.evidencia_key:
        try:
            storage.delete_object(log.evidencia_key)
            log.evidencia_purgada_en = utcnow()
        except Exception:  # noqa: BLE001
            # Que el bucket no responda no puede impedir marcar la evidencia como
            # rechazada: dejarla aprobada sería lo peor de los dos mundos.
            logger.error("No se pudo borrar la evidencia rechazada", extra={"log_id": log.id})

    session.add(log)
    session.commit()
    session.refresh(log)

    notifications.evidencia_rechazada(session, autor, log.id, nota)
    capture(Event.JURY_RESOLVED, str(autor.id), {"resultado": "rechazada", "auto": False})
    logger.info("Evidencia rechazada por el jurado", extra={"log_id": log.id})
    return log


# --- Caducidad ---


def resolver_caducadas(session: Session, ahora=None) -> int:  # noqa: ANN001
    """Aprueba la evidencia que lleva demasiado tiempo esperando voto. La ejecuta el worker.

    Sin esto, quien tenga compañeros poco activos se quedaría con su evidencia en revisión
    indefinidamente. El silencio del clan no puede ser un veredicto.
    """
    limite = (ahora or utcnow()) - timedelta(hours=game.JURY_AUTO_APPROVE_HOURS)
    caducadas = session.exec(
        select(HabitLog).where(
            HabitLog.estado == LogStatus.EN_REVISION,
            HabitLog.motivo_revision == ModerationFlag.JURADO,
            col(HabitLog.registrado_en) < limite,
        )
    ).all()

    for log in caducadas:
        autor = session.get(User, log.user_id)
        if autor is None:
            continue
        _aprobar(session, log, autor, por_caducidad=True)

    if caducadas:
        logger.info("Jurado caducado resuelto", extra={"evidencias": len(caducadas)})
    return len(caducadas)


def contar_pendientes_de(session: Session, user: User) -> int:
    """Cuántas evidencias esperan el voto de esta persona. Lo pinta el HUD."""
    return len(pendientes(session, user, limite=100))
