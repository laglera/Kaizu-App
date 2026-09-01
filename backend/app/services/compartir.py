"""Compartir la boleta: congelar treinta días en un enlace público (Fase 3, tarea 6).

Es el único canal de crecimiento orgánico del producto y la única superficie sin sesión,
así que las tres reglas que lo gobiernan están escritas en el modelo y se cumplen aquí:
se comparte una copia y no una consulta, solo agregados y nunca evidencia, y se puede
retirar.

**Qué entra en la tarjeta**: nombre visible, nivel, racha, días perfectos, porcentaje de
cumplimiento y cuántas evidencias se registraron. **Qué no**: los nombres de los hábitos
—que describen a la persona más de lo que espera—, la evidencia, el correo y cualquier
forma de contactar con ella. Un enlace público que permitiera escribir a alguien sería
otra cosa distinta de una boleta.
"""

from __future__ import annotations

import logging

from sqlmodel import Session, col, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core.errors import NotFoundError
from app.core.security import generate_opaque_token
from app.db.types import utcnow
from app.models.shared_card import SharedCard
from app.models.user import User
from app.services import stats as stats_service

logger = logging.getLogger(__name__)


def _snapshot(user: User, boleta: stats_service.Boleta) -> dict:
    """Lo que se congela. Cualquier campo que se añada aquí se vuelve público: la lista es
    corta a propósito y conviene que siga siéndolo."""
    return {
        "nombre": user.display_name or user.username,
        "desde": boleta.desde.isoformat(),
        "hasta": boleta.hasta.isoformat(),
        "dias_con_datos": boleta.dias_con_datos,
        "dias_perfectos": boleta.dias_perfectos,
        "cumplimiento": boleta.cumplimiento,
        "habitos_cumplidos": boleta.habitos_cumplidos,
        "evidencias": boleta.evidencias,
        "nivel": boleta.nivel,
        "racha_actual": boleta.racha_actual,
        "racha_maxima": boleta.racha_maxima,
    }


def activa_de(session: Session, user: User) -> SharedCard | None:
    return session.exec(
        select(SharedCard)
        .where(SharedCard.user_id == user.id, col(SharedCard.revocada_en).is_(None))
        .order_by(col(SharedCard.creada_en).desc())
    ).first()


def compartir(session: Session, user: User, dias: int = 30) -> SharedCard:
    """Congela la boleta actual en un enlace nuevo y retira el anterior.

    Solo una viva por persona: dos enlaces en circulación significan que uno enseña datos
    de hace un mes sin que nadie recuerde que sigue publicado.
    """
    anterior = activa_de(session, user)
    if anterior is not None:
        anterior.revocada_en = utcnow()
        session.add(anterior)

    tarjeta = SharedCard(
        user_id=user.id,
        slug=generate_opaque_token(),
        datos=_snapshot(user, stats_service.boleta(session, user, dias)),
    )
    session.add(tarjeta)
    session.commit()
    session.refresh(tarjeta)

    capture(Event.CARD_SHARED, str(user.id))
    return tarjeta


def revocar(session: Session, user: User) -> None:
    tarjeta = activa_de(session, user)
    if tarjeta is None:
        raise NotFoundError("No tienes ninguna boleta compartida", code="sin_boleta_compartida")
    tarjeta.revocada_en = utcnow()
    session.add(tarjeta)
    session.commit()


def leer(session: Session, slug: str) -> SharedCard:
    """La tarjeta pública. Es lo único de Kaizu que responde sin sesión."""
    tarjeta = session.exec(select(SharedCard).where(SharedCard.slug == slug)).first()
    # Mismo 404 para "no existe" y "retirada": una vez publicado el enlace, distinguirlas
    # solo sirve para confirmar que esa persona existe.
    if tarjeta is None or not tarjeta.activa or tarjeta.user_id is None:
        raise NotFoundError("Esta boleta no existe o ya no se comparte", code="boleta_no_publica")
    return tarjeta
