"""La economía mínima de monedas (DECISIONS.md §2.5, opción A).

Un solo artículo en el MVP: el escudo de racha. La alternativa que se descartó era retirar
las monedas del HUD hasta la Fase 3, y el motivo de descartarla es que un contador que
sube y no se gasta en nada le enseña al usuario que los números del HUD no significan
nada —y esa lección la aplica después al HP y a la racha, que sí importan—.

Las monedas **no se pueden comprar con dinero** y no lo harán: PROJECT.md descarta las
apuestas y el prize pool, y una moneda comprable convierte el escudo de racha en la
posibilidad de pagar por no fallar. Lo que se vende en la Fase 5 es la suscripción.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlmodel import Session

from app.core import game
from app.core.errors import ConflictError
from app.models.user import User

logger = logging.getLogger(__name__)

ESCUDO_RACHA = "escudo_racha"

# Cuántos escudos puede acumular una persona. Sin tope, quien lleva medio año jugando
# guarda veinte y deja de existir el riesgo de perder la racha, que es la mitad de la
# tensión del juego.
MAX_ESCUDOS = 3


@dataclass(slots=True)
class Articulo:
    codigo: str
    nombre: str
    descripcion: str
    precio: int
    en_posesion: int
    maximo: int
    asequible: bool
    motivo_no_disponible: str | None


def catalogo(user: User) -> list[Articulo]:
    lleno = user.escudos_racha >= MAX_ESCUDOS
    sin_monedas = user.coins < game.COST_STREAK_SHIELD
    return [
        Articulo(
            codigo=ESCUDO_RACHA,
            nombre="Escudo de racha",
            descripcion=(
                "Absorbe un día fallado sin romper la racha. Se gasta solo, en el cierre "
                "del día en que hace falta."
            ),
            precio=game.COST_STREAK_SHIELD,
            en_posesion=user.escudos_racha,
            maximo=MAX_ESCUDOS,
            asequible=not lleno and not sin_monedas,
            motivo_no_disponible=(
                f"Ya tienes {MAX_ESCUDOS}, el máximo"
                if lleno
                else f"Te faltan {game.COST_STREAK_SHIELD - user.coins} monedas"
                if sin_monedas
                else None
            ),
        )
    ]


def comprar(session: Session, user: User, codigo: str) -> User:
    if codigo != ESCUDO_RACHA:
        raise ConflictError("Ese artículo no existe", code="articulo_no_encontrado")
    if user.escudos_racha >= MAX_ESCUDOS:
        raise ConflictError(
            f"Ya tienes {MAX_ESCUDOS} escudos, el máximo que se puede guardar",
            code="limite_escudos",
        )
    if user.coins < game.COST_STREAK_SHIELD:
        raise ConflictError(
            f"Te faltan {game.COST_STREAK_SHIELD - user.coins} monedas",
            code="monedas_insuficientes",
        )

    user.coins -= game.COST_STREAK_SHIELD
    user.escudos_racha += 1
    session.add(user)
    session.commit()
    session.refresh(user)
    logger.info("Escudo comprado", extra={"user_id": user.id, "escudos": user.escudos_racha})
    return user
