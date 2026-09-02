"""Proponer un hábito para el catálogo, votarlo y —si lo aprueban— verlo entrar.

**El voto ordena la cola, no decide.** Una propuesta con doscientos votos sigue necesitando
que un administrador la apruebe. El catálogo es la cara del producto —es lo primero que ve
alguien que se registra— y un umbral automático convertiría el ranking en el objetivo:
basta con un grupo coordinado para meter cualquier cosa. Los votos dicen qué merece
mirarse primero, que es justo lo que hace falta cuando hay cien propuestas y un rato
libre.

**Una propuesta abierta por persona.** No es un límite de generosidad sino el freno más
simple contra el ruido: quien tiene diez ideas manda la mejor y espera respuesta.

**Duplicados**: se comparan nombres normalizados —sin acentos, sin mayúsculas— contra el
catálogo y contra lo que ya está abierto. No pilla "correr media hora" frente a "salir a
correr", y no pretende: para eso está la persona que revisa.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.core import game
from app.core.errors import ConflictError, NotFoundError
from app.db.types import utcnow
from app.models.enums import EstadoPropuesta
from app.models.habit import HabitTemplate
from app.models.proposal import HabitProposal, ProposalVote
from app.models.user import User
from app.schemas.propuesta import PropuestaCreate
from app.services import notifications

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PropuestaConVotos:
    propuesta: HabitProposal
    votos: int
    autor: str | None
    he_votado: bool

    @property
    def destacada(self) -> bool:
        """Con apoyo suficiente para que merezca la pena mirarla ya."""
        return self.votos >= game.PROPOSAL_VOTOS_DESTACADA


# --- Consultas ---


def abiertas(session: Session, user: User) -> list[PropuestaConVotos]:
    """Las propuestas vivas, más votadas primero."""
    filas = session.exec(
        select(HabitProposal).where(HabitProposal.estado == EstadoPropuesta.ABIERTA)
    )
    return _con_votos(session, user, list(filas))


def resueltas(session: Session, user: User, limite: int = 20) -> list[PropuestaConVotos]:
    """Las últimas decididas. Se enseñan a propósito: un proceso en el que solo se ven
    las peticiones pendientes parece un buzón sin nadie al otro lado."""
    filas = session.exec(
        select(HabitProposal)
        .where(HabitProposal.estado != EstadoPropuesta.ABIERTA)
        .order_by(col(HabitProposal.resuelta_en).desc())
        .limit(limite)
    )
    return _con_votos(session, user, list(filas), ordenar=False)


def get(session: Session, propuesta_id: int) -> HabitProposal:
    propuesta = session.get(HabitProposal, propuesta_id)
    if propuesta is None:
        raise NotFoundError("Esa propuesta no existe", code="propuesta_no_encontrada")
    return propuesta


def _con_votos(
    session: Session, user: User, propuestas: list[HabitProposal], ordenar: bool = True
) -> list[PropuestaConVotos]:
    if not propuestas:
        return []

    ids = [p.id for p in propuestas]
    recuentos = dict(
        session.exec(
            select(ProposalVote.proposal_id, func.count())
            .where(col(ProposalVote.proposal_id).in_(ids))
            .group_by(col(ProposalVote.proposal_id))
        ).all()
    )
    mios = {
        fila.proposal_id
        for fila in session.exec(
            select(ProposalVote).where(
                col(ProposalVote.proposal_id).in_(ids), ProposalVote.user_id == user.id
            )
        )
    }
    autores = {
        u.id: u.username
        for u in session.exec(
            select(User).where(col(User.id).in_([p.autor_id for p in propuestas if p.autor_id]))
        )
    }

    salida = [
        PropuestaConVotos(
            propuesta=p,
            votos=int(recuentos.get(p.id, 0)),
            autor=autores.get(p.autor_id) if p.autor_id else None,
            he_votado=p.id in mios,
        )
        for p in propuestas
    ]
    if ordenar:
        salida.sort(key=lambda item: (-item.votos, item.propuesta.creada_en))
    return salida


# --- Proponer ---


def crear(session: Session, user: User, datos: PropuestaCreate) -> HabitProposal:
    """Registra una propuesta. Nace con el voto de su autor, que es el primero que la apoya."""
    _exigir_hueco(session, user)
    normalizado = normalizar(datos.nombre)
    _exigir_no_duplicado(session, normalizado)

    propuesta = HabitProposal(
        autor_id=user.id,
        nombre=datos.nombre.strip(),
        descripcion=datos.descripcion.strip(),
        categoria=datos.categoria,
        criterio_exito=datos.criterio_exito.strip(),
        tipo_evidencia=datos.tipo_evidencia,
        dificultad=datos.dificultad,
        metrica_nombre=datos.metrica_nombre,
        metrica_unidad=datos.metrica_unidad,
        meta_metrica=datos.meta_metrica,
        nombre_normalizado=normalizado,
    )
    session.add(propuesta)
    session.commit()
    session.refresh(propuesta)

    votar(session, user, propuesta)
    logger.info("Propuesta creada", extra={"user_id": user.id, "propuesta": propuesta.id})
    return propuesta


def _exigir_hueco(session: Session, user: User) -> None:
    abiertas_del_usuario = session.exec(
        select(HabitProposal).where(
            HabitProposal.autor_id == user.id,
            HabitProposal.estado == EstadoPropuesta.ABIERTA,
        )
    ).first()
    if abiertas_del_usuario is not None:
        raise ConflictError(
            "Ya tienes una propuesta esperando respuesta. Cuando se resuelva podrás mandar otra.",
            code="propuesta_pendiente",
        )


def _exigir_no_duplicado(session: Session, normalizado: str) -> None:
    en_catalogo = session.exec(
        select(HabitTemplate).where(col(HabitTemplate.activo).is_(True))
    ).all()
    if any(normalizar(t.nombre) == normalizado for t in en_catalogo):
        raise ConflictError("Ese hábito ya está en el catálogo", code="ya_en_catalogo")

    repetida = session.exec(
        select(HabitProposal).where(
            HabitProposal.nombre_normalizado == normalizado,
            HabitProposal.estado == EstadoPropuesta.ABIERTA,
        )
    ).first()
    if repetida is not None:
        raise ConflictError(
            "Alguien ya ha propuesto ese hábito. Vótalo en lugar de repetirlo.",
            code="propuesta_duplicada",
        )


def retirar(session: Session, user: User, propuesta: HabitProposal) -> None:
    """El autor retira su propuesta mientras siga abierta."""
    if propuesta.autor_id != user.id:
        raise NotFoundError("Esa propuesta no existe", code="propuesta_no_encontrada")
    _exigir_abierta(propuesta)
    session.delete(propuesta)
    session.commit()


# --- Votar ---


def votar(session: Session, user: User, propuesta: HabitProposal) -> None:
    """Idempotente: votar dos veces es haber votado una."""
    _exigir_abierta(propuesta)
    try:
        session.add(ProposalVote(proposal_id=propuesta.id, user_id=user.id))
        session.commit()
    except IntegrityError:
        session.rollback()


def retirar_voto(session: Session, user: User, propuesta: HabitProposal) -> None:
    _exigir_abierta(propuesta)
    voto = session.exec(
        select(ProposalVote).where(
            ProposalVote.proposal_id == propuesta.id, ProposalVote.user_id == user.id
        )
    ).first()
    if voto is not None:
        session.delete(voto)
        session.commit()


def contar_votos(session: Session, propuesta: HabitProposal) -> int:
    return int(
        session.exec(
            select(func.count())
            .select_from(ProposalVote)
            .where(ProposalVote.proposal_id == propuesta.id)
        ).one()
    )


def _exigir_abierta(propuesta: HabitProposal) -> None:
    if propuesta.estado is not EstadoPropuesta.ABIERTA:
        raise ConflictError("Esa propuesta ya está resuelta", code="propuesta_resuelta")


# --- Resolución (administración) ---


def aprobar(session: Session, admin: User, propuesta: HabitProposal) -> HabitTemplate:
    """Crea la plantilla en el catálogo y marca la propuesta como aprobada.

    El recuento de votos se **congela** en la plantilla: a partir de aquí ya no es estado
    derivado sino el histórico de con cuánto apoyo entró, igual que el XP final de una
    temporada cerrada.
    """
    _exigir_abierta(propuesta)

    plantilla = HabitTemplate(
        slug=_slug_libre(session, propuesta.nombre),
        nombre=propuesta.nombre,
        descripcion=propuesta.descripcion,
        categoria=propuesta.categoria,
        criterio_exito=propuesta.criterio_exito,
        tipo_evidencia=propuesta.tipo_evidencia,
        dificultad=propuesta.dificultad,
        metrica_nombre=propuesta.metrica_nombre,
        metrica_unidad=propuesta.metrica_unidad,
        meta_metrica=propuesta.meta_metrica,
        votos=contar_votos(session, propuesta),
        # Al final de su categoría: el catálogo sembrado abre cada sección, y lo que
        # llega después se pone detrás en vez de colarse en medio.
        orden=999,
    )
    session.add(plantilla)
    session.commit()
    session.refresh(plantilla)

    propuesta.estado = EstadoPropuesta.APROBADA
    propuesta.template_id = plantilla.id
    propuesta.resuelta_por_id = admin.id
    propuesta.resuelta_en = utcnow()
    session.add(propuesta)
    session.commit()

    _avisar(session, propuesta, aprobada=True)
    logger.info("Propuesta aprobada", extra={"propuesta": propuesta.id, "admin": admin.id})
    return plantilla


def rechazar(session: Session, admin: User, propuesta: HabitProposal, motivo: str) -> HabitProposal:
    """Rechaza con un motivo, que es obligatorio: un "no" sin explicación es la forma más
    rápida de que nadie vuelva a proponer nada."""
    _exigir_abierta(propuesta)
    propuesta.estado = EstadoPropuesta.RECHAZADA
    propuesta.motivo_resolucion = motivo.strip()
    propuesta.resuelta_por_id = admin.id
    propuesta.resuelta_en = utcnow()
    session.add(propuesta)
    session.commit()
    session.refresh(propuesta)

    _avisar(session, propuesta, aprobada=False)
    return propuesta


def _avisar(session: Session, propuesta: HabitProposal, aprobada: bool) -> None:
    if propuesta.autor_id is None:
        return
    autor = session.get(User, propuesta.autor_id)
    if autor is None:
        return
    notifications.propuesta_resuelta(
        session, autor, propuesta.nombre, aprobada, propuesta.motivo_resolucion
    )


# --- Utilidades ---


def normalizar(nombre: str) -> str:
    """Minúsculas, sin acentos y sin espacios de más: la forma con la que se comparan.

    No pretende detectar sinónimos —"correr media hora" y "salir a correr" son distintos
    para esta función—; pilla el caso que de verdad se repite, que es el mismo hábito
    escrito con otra caja o con otra tilde.
    """
    sin_acentos = unicodedata.normalize("NFKD", nombre.strip().lower())
    sin_acentos = "".join(c for c in sin_acentos if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_acentos)[:80]


def _slug_libre(session: Session, nombre: str) -> str:
    """Un slug legible y libre. El slug es la identidad estable de una plantilla, así que
    no puede chocar con ninguno del catálogo sembrado."""
    base = re.sub(r"[^a-z0-9]+", "-", normalizar(nombre)).strip("-")[:56] or "habito"
    candidato = base
    n = 2
    while session.exec(select(HabitTemplate).where(HabitTemplate.slug == candidato)).first():
        candidato = f"{base}-{n}"
        n += 1
    return candidato
