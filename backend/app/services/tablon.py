"""Tablón del clan: escribir, leer y retirar (Fase 3, tarea 8).

La tarea 8 del PROJECT.md se dejaba a evaluación —"chat básico, evaluar complejidad vs
valor"—, y la evaluación se ve en el tamaño de este módulo: **es un tablón, no una
mensajería**. Nada de privados, adjuntos, respuestas anidadas, edición ni tiempo real.

La razón no es la complejidad técnica sino la que arrastra: un chat completo entre seis
personas que ya comparten fotos personales trae moderación de mensajería privada,
historial que entregar en una solicitud de RGPD y una superficie de acoso que el resto
del producto se ha cuidado mucho de no abrir. Lo que sí hace falta —que alguien pueda
decir "hoy no puedo, me he lesionado" antes de que sus compañeros lo lean como un
abandono— cabe entero en un tablón.

**Solo se lee estando dentro.** La frontera es la misma que la del día del clan y la del
jurado: `clanes.exigir_mismo_clan` para las acciones sobre un mensaje ajeno, y la
pertenencia viva para leer. Quien sale del clan deja de ver el tablón en el acto, incluidos
los mensajes que escribió.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlmodel import Session, col, func, select

from app.core import game
from app.core.errors import BadRequestError, ForbiddenError, NotFoundError, TooManyRequestsError
from app.db.types import utcnow
from app.models.clan import Clan
from app.models.message import ClanMessage
from app.models.user import User
from app.services import clanes as clanes_service

logger = logging.getLogger(__name__)


def _clan_o_error(session: Session, user: User) -> Clan:
    clan = clanes_service.clan_de(session, user)
    if clan is None:
        raise NotFoundError("No perteneces a ningún clan", code="sin_clan")
    return clan


def leer(session: Session, user: User, limite: int = 50) -> tuple[Clan, list[ClanMessage]]:
    """Los últimos mensajes, del más antiguo al más reciente.

    Se devuelven también los retirados: la pantalla los pinta como "mensaje retirado" en
    vez de saltárselos, porque una conversación con agujeros silenciosos se lee peor que
    una con huecos explicados.
    """
    clan = _clan_o_error(session, user)
    mensajes = session.exec(
        select(ClanMessage)
        .where(ClanMessage.clan_id == clan.id)
        .order_by(col(ClanMessage.creado_en).desc())
        .limit(limite)
    ).all()
    return clan, list(reversed(mensajes))


def escribir(session: Session, user: User, texto: str) -> ClanMessage:
    clan = _clan_o_error(session, user)

    limpio = texto.strip()
    if not limpio:
        raise BadRequestError("Escribe algo antes de enviar", code="mensaje_vacio")
    if len(limpio) > game.CLAN_MESSAGE_MAX_CHARS:
        raise BadRequestError(
            f"El mensaje no puede pasar de {game.CLAN_MESSAGE_MAX_CHARS} caracteres",
            code="mensaje_largo",
        )
    _exigir_ritmo_humano(session, user)

    mensaje = ClanMessage(clan_id=clan.id, autor_id=user.id, texto=limpio)
    session.add(mensaje)
    session.commit()
    session.refresh(mensaje)
    return mensaje


def retirar(session: Session, user: User, mensaje_id: int) -> None:
    """Quita un mensaje. Su autor siempre; quien lidera el clan, también.

    El líder puede porque es la única moderación que existe aquí dentro: sin ella, la
    única respuesta a un mensaje fuera de lugar sería expulsar a quien lo escribió, que es
    desproporcionado para un exabrupto.
    """
    clan = _clan_o_error(session, user)
    mensaje = session.get(ClanMessage, mensaje_id)
    # Mismo 404 para "no existe" y "es de otro clan": distinguirlos permitiría recorrer
    # ids para saber qué se ha escrito en clanes ajenos.
    if mensaje is None or mensaje.clan_id != clan.id:
        raise NotFoundError("Ese mensaje no existe", code="mensaje_no_encontrado")
    if not mensaje.visible:
        return

    membresia = clanes_service.membresia_activa(session, user)
    es_lider = membresia is not None and membresia.es_lider
    if mensaje.autor_id != user.id and not es_lider:
        raise ForbiddenError("Solo puedes retirar tus propios mensajes", code="mensaje_ajeno")

    mensaje.borrado_en = utcnow()
    session.add(mensaje)
    session.commit()


def _exigir_ritmo_humano(session: Session, user: User) -> None:
    """Freno anti-inundación. Seis personas sin límite bastan para que el tablón no se lea."""
    desde = utcnow() - timedelta(hours=1)
    recientes = session.exec(
        select(func.count())
        .select_from(ClanMessage)
        .where(ClanMessage.autor_id == user.id, col(ClanMessage.creado_en) >= desde)
    ).one()
    if int(recientes) >= game.CLAN_MESSAGES_PER_HOUR:
        raise TooManyRequestsError(
            "Has escrito muchos mensajes seguidos. Espera un poco.", code="demasiados_mensajes"
        )
