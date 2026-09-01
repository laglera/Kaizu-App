"""Clanes: crear, entrar por enlace, salir y ver el día del grupo (PROJECT.md §7, Fase 3).

Es la pieza de la que cuelga el resto de la fase: el jurado necesita un grupo que juzgue,
la liga necesita a quién compararse y los retos necesitan a quién retar. Por eso se
construye primero y por eso su frontera de visibilidad se define aquí una sola vez —
`exigir_mismo_clan`— en lugar de repetirse en cada endpoint que enseñe evidencia ajena.

**Qué ve un miembro del clan**: los hábitos de hoy de sus compañeros, si los han
cumplido, su evidencia y su nivel, racha y HP. **Qué no ve**: el correo, la fecha de
nacimiento ni el histórico. La frontera es `UserPublic`, la misma que ya usa el compañero.

**El líder no es un administrador.** Puede rotar el enlace, expulsar y disolver; no puede
ver nada que los demás no vean ni tocar la evidencia de nadie. Lo contrario convertiría
el clan en una jerarquía, y lo que se quiere es un grupo de iguales con alguien que
sostiene la puerta.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlmodel import Session, col, func, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import generate_opaque_token, hash_token
from app.core.time import local_today
from app.db.types import utcnow
from app.models.clan import Clan, ClanMember
from app.models.enums import ClanRole
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)


# --- Consultas ---


def membresia_activa(session: Session, user: User) -> ClanMember | None:
    return session.exec(
        select(ClanMember).where(
            ClanMember.user_id == user.id,
            col(ClanMember.salido_en).is_(None),
        )
    ).first()


def clan_de(session: Session, user: User) -> Clan | None:
    membresia = membresia_activa(session, user)
    if membresia is None:
        return None
    clan = session.get(Clan, membresia.clan_id)
    return clan if clan is not None and clan.activo else None


def miembros(session: Session, clan: Clan) -> list[ClanMember]:
    """Membresías vivas, con el líder primero y el resto por antigüedad."""
    filas = session.exec(
        select(ClanMember)
        .where(ClanMember.clan_id == clan.id, col(ClanMember.salido_en).is_(None))
        .order_by(col(ClanMember.unido_en))
    ).all()
    return sorted(filas, key=lambda m: (not m.es_lider, m.unido_en))


def contar_miembros(session: Session, clan: Clan) -> int:
    total = session.exec(
        select(func.count())
        .select_from(ClanMember)
        .where(ClanMember.clan_id == clan.id, col(ClanMember.salido_en).is_(None))
    ).one()
    return int(total)


def usuarios_del_clan(session: Session, clan: Clan) -> list[User]:
    ids = [m.user_id for m in miembros(session, clan)]
    if not ids:
        return []
    encontrados = {u.id: u for u in session.exec(select(User).where(col(User.id).in_(ids))).all()}
    # Se recorre `ids` y no el resultado de la consulta para conservar el orden de
    # `miembros()`: el líder primero es una decisión de la pantalla, no del planificador.
    return [encontrados[i] for i in ids if i in encontrados]


# --- Ciclo de vida ---


def crear(
    session: Session, user: User, nombre: str, descripcion: str | None = None
) -> tuple[Clan, str]:
    """Funda un clan y devuelve el código de invitación en claro, que solo existe aquí."""
    if membresia_activa(session, user) is not None:
        raise ConflictError(
            "Ya perteneces a un clan. Sal del actual antes de fundar otro.",
            code="ya_tiene_clan",
        )

    codigo = generate_opaque_token()
    clan = Clan(
        nombre=nombre.strip(),
        descripcion=(descripcion or "").strip() or None,
        fundador_id=user.id,
        codigo_hash=hash_token(codigo),
    )
    session.add(clan)
    session.commit()
    session.refresh(clan)

    session.add(ClanMember(clan_id=clan.id, user_id=user.id, rol=ClanRole.LIDER))
    session.commit()

    capture(Event.CLAN_CREATED, str(user.id))
    return clan, codigo


def rotar_codigo(session: Session, user: User) -> str:
    """Invalida el enlace anterior y devuelve uno nuevo. Solo el líder.

    Es la única defensa contra un código filtrado: como no caduca solo, alguien tiene que
    poder retirarlo.
    """
    clan, membresia = _clan_del_lider(session, user)
    codigo = generate_opaque_token()
    clan.codigo_hash = hash_token(codigo)
    session.add(clan)
    session.commit()
    return codigo


def previsualizar(session: Session, codigo: str) -> tuple[Clan, int]:
    """Qué clan hay detrás del enlace, antes de entrar."""
    clan = _buscar_por_codigo(session, codigo)
    return clan, contar_miembros(session, clan)


def unirse(session: Session, user: User, codigo: str) -> Clan:
    clan = _buscar_por_codigo(session, codigo)

    if membresia_activa(session, user) is not None:
        raise ConflictError("Ya perteneces a un clan", code="ya_tiene_clan")
    if contar_miembros(session, clan) >= clan.max_miembros:
        raise ConflictError(
            f"Este clan está lleno ({clan.max_miembros} miembros)", code="clan_lleno"
        )

    session.add(ClanMember(clan_id=clan.id, user_id=user.id, rol=ClanRole.MIEMBRO))
    session.commit()

    for otro in usuarios_del_clan(session, clan):
        if otro.id != user.id:
            notifications.clan_miembro_nuevo(session, otro, user, clan)

    capture(Event.CLAN_JOINED, str(user.id))
    return clan


def salir(session: Session, user: User) -> None:
    """Deja el clan. Si era el líder, el mando pasa al miembro más antiguo.

    Nadie necesita permiso para irse: se comparten fotos personales, y exigir la venia del
    líder para salir convertiría la puerta en una trampa. Si el que se va es el último, el
    clan se disuelve en lugar de quedarse como un grupo vacío al que nadie puede entrar
    —el enlace lo custodiaba el líder que acaba de marcharse—.
    """
    membresia = membresia_activa(session, user)
    if membresia is None:
        raise NotFoundError("No perteneces a ningún clan", code="sin_clan")

    clan = session.get(Clan, membresia.clan_id)
    _archivar(session, membresia)

    if clan is None:
        return

    restantes = miembros(session, clan)
    if not restantes:
        clan.disuelto_en = utcnow()
        session.add(clan)
        session.commit()
        return

    if membresia.es_lider:
        _traspasar_liderazgo(session, clan, restantes)

    for otro in usuarios_del_clan(session, clan):
        notifications.clan_miembro_salio(session, otro, user, clan)

    capture(Event.CLAN_LEFT, str(user.id))


def expulsar(session: Session, user: User, miembro_id: int) -> None:
    """El líder saca a alguien del clan."""
    clan, _ = _clan_del_lider(session, user)
    if miembro_id == user.id:
        raise ConflictError(
            "Para salir del clan usa salir, no expulsarte a ti mismo", code="autoexpulsion"
        )

    objetivo = session.exec(
        select(ClanMember).where(
            ClanMember.clan_id == clan.id,
            ClanMember.user_id == miembro_id,
            col(ClanMember.salido_en).is_(None),
        )
    ).first()
    if objetivo is None:
        raise NotFoundError("Esa persona no está en tu clan", code="no_es_miembro")

    _archivar(session, objetivo)

    expulsado = session.get(User, miembro_id)
    if expulsado is not None:
        notifications.clan_expulsado(session, expulsado, clan)


def disolver(session: Session, user: User) -> None:
    """Cierra el clan para todos. Solo el líder."""
    clan, _ = _clan_del_lider(session, user)

    afectados = [u for u in usuarios_del_clan(session, clan) if u.id != user.id]
    ahora = utcnow()
    for membresia in miembros(session, clan):
        membresia.salido_en = ahora
        session.add(membresia)
    clan.disuelto_en = ahora
    session.add(clan)
    session.commit()

    for otro in afectados:
        notifications.clan_disuelto(session, otro, clan)


# --- Visibilidad ---


def exigir_mismo_clan(session: Session, user: User, otro: User) -> Clan:
    """Nadie ve la evidencia de quien no comparte clan con él.

    Vive en el servicio y no en el router porque la responden varios endpoints —el día del
    clan, el aplauso, el jurado— y repartida acabaría olvidada en uno de ellos.
    """
    clan = clan_de(session, user)
    if clan is None:
        raise NotFoundError("No perteneces a ningún clan", code="sin_clan")
    otro_clan = clan_de(session, otro)
    if otro_clan is None or otro_clan.id != clan.id:
        raise ForbiddenError("Esa persona no está en tu clan", code="no_es_companero_de_clan")
    return clan


def dia_del_clan(session: Session, user: User, dia: date | None = None):
    """El día de cada miembro del clan: qué le tocaba, qué ha cumplido y su evidencia.

    Una llamada para la pantalla entera. El día es el *de cada uno*: dos miembros en husos
    distintos no comparten "hoy", y enseñar el día equivocado de alguien hace que la
    pantalla parezca rota (mismo criterio que en el compañero).
    """
    from app.services import logs as logs_service

    clan = clan_de(session, user)
    if clan is None:
        raise NotFoundError("No perteneces a ningún clan", code="sin_clan")

    resultado = []
    for miembro in usuarios_del_clan(session, clan):
        suyo = dia or local_today(miembro.timezone)
        resultado.append(
            (
                miembro,
                suyo,
                logs_service.habitos_del_dia(session, miembro, suyo),
                logs_service.logs_del_dia(session, miembro, suyo),
            )
        )
    return clan, resultado


# --- Internos ---


def _archivar(session: Session, membresia: ClanMember) -> None:
    membresia.salido_en = utcnow()
    session.add(membresia)
    session.commit()


def _traspasar_liderazgo(session: Session, clan: Clan, restantes: list[ClanMember]) -> None:
    """El mando al miembro vivo más antiguo. Un clan sin líder no puede invitar ni cerrar."""
    heredero = min(restantes, key=lambda m: m.unido_en)
    heredero.rol = ClanRole.LIDER
    session.add(heredero)
    session.commit()

    nuevo_lider = session.get(User, heredero.user_id)
    if nuevo_lider is not None:
        notifications.clan_liderazgo(session, nuevo_lider, clan)


def _clan_del_lider(session: Session, user: User) -> tuple[Clan, ClanMember]:
    membresia = membresia_activa(session, user)
    if membresia is None:
        raise NotFoundError("No perteneces a ningún clan", code="sin_clan")
    if not membresia.es_lider:
        raise ForbiddenError("Solo quien lidera el clan puede hacer eso", code="no_es_lider")
    clan = session.get(Clan, membresia.clan_id)
    if clan is None or not clan.activo:
        raise NotFoundError("Ese clan ya no existe", code="clan_no_encontrado")
    return clan, membresia


def _buscar_por_codigo(session: Session, codigo: str) -> Clan:
    clan = session.exec(select(Clan).where(Clan.codigo_hash == hash_token(codigo))).first()
    # El mismo error para "no existe" y "disuelto": distinguirlos permitiría comprobar qué
    # códigos han existido alguna vez.
    if clan is None or not clan.activo:
        raise NotFoundError("Este enlace no existe o ya no vale", code="invitacion_invalida")
    return clan
