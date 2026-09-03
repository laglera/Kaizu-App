"""El embudo de free a premium, calculado contra la base de datos (Fase 5, tarea 4).

**Por qué contra la base de datos y no contra PostHog.** Los eventos de producto viajan a
PostHog desde la Fase 0 y ahí está el embudo bueno —el que sabe cuánta gente vio la
pantalla y no pulsó—, pero la analítica está apagada por defecto y puede estarlo el día en
que haga falta mirar. Estas cifras salen de las filas que existen siempre, así que la
pregunta "¿cuánta gente paga?" tiene respuesta en cualquier despliegue, con o sin
proveedor de analítica contratado.

Las dos fuentes no compiten, se complementan: aquí está el **estado** —cuánta gente hay,
cuánta paga, cuánta se ha ido— y en PostHog el **camino** hasta él.

**Lo que estas cifras no pueden decir todavía.** Ajustar la propuesta con datos reales de
uso, que es la segunda mitad de la tarea 4, exige usuarios reales, y no los hay: el
despliegue a producción sigue pendiente desde la Fase 2. Lo que se entrega es el
instrumento y los umbrales con los que se decidirá, escritos ahora que no hay ninguna
cifra que justificar (ADR-032):

- **Conversión sobre activas por debajo del 1 %** tras tres meses abiertos: la oferta no
  vale lo que se pide. La respuesta es cambiar *qué* incluye, no bajar el precio, y desde
  luego no meter ventaja de juego, que es la única palanca que no se va a tocar.
- **Por encima del 8 %**: sospechar antes de celebrar. O el precio está por debajo de lo
  que la gente pagaría, o algo que debería ser gratis ha quedado dentro.
- **Bajas por encima del 10 % mensual**: no se está entregando lo prometido. Mirar primero
  si quien se va usaba la analítica larga, que es el único beneficio con sustancia.
- **Muro de la analítica (`premium_wall_hit`) muy alto y conversión baja**: la función se
  quiere y el precio o el momento están mal. Es el cruce más informativo de los cuatro, y
  el que solo se puede leer en PostHog.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlmodel import Session, col, func, select

from app.db.types import utcnow
from app.models.day_close import DayClose
from app.models.enums import EstadoSuscripcion, PlanPremium
from app.models.subscription import Subscription
from app.models.user import User
from app.services import premium as premium_service

# La ventana con la que se miran altas, bajas y actividad. Treinta días: coincide con la
# de la boleta y con la de retención de PROJECT.md §8, y comparar dos cifras calculadas
# sobre ventanas distintas es la forma más fácil de sacar una conclusión falsa.
VENTANA_DIAS = 30


@dataclass(frozen=True, slots=True)
class Conversion:
    ventana_dias: int
    # --- La base sobre la que se convierte ---
    usuarios: int
    verificados: int
    # Con al menos un día cerrado en la ventana. Es el denominador honesto: quien se
    # registró y no volvió nunca no es alguien que haya decidido no pagar.
    activos: int
    # --- Lo convertido ---
    premium: int
    tasa_sobre_usuarios: float
    tasa_sobre_activos: float
    por_plan: dict[str, int]
    # --- Movimiento en la ventana ---
    altas: int
    bajas: int
    # Los que siguen pagando pero ya han apagado la renovación. Es la cifra que avisa
    # antes de que la baja ocurra, cuando todavía se puede preguntar por qué.
    cancelaciones_pendientes: int
    impagadas: int


def conversion(session: Session, ventana_dias: int = VENTANA_DIAS) -> Conversion:
    ahora = utcnow()
    desde = ahora - timedelta(days=ventana_dias)

    usuarios = _contar(session, select(func.count()).select_from(User))
    verificados = _contar(
        session,
        select(func.count()).select_from(User).where(col(User.email_verificado_en).is_not(None)),
    )
    activos = _contar(
        session,
        select(func.count(func.distinct(DayClose.user_id))).where(
            col(DayClose.fecha_local) >= desde.date()
        ),
    )

    vivas = session.exec(
        select(Subscription).where(
            col(Subscription.estado).in_(premium_service.ESTADOS_CON_ACCESO),
            col(Subscription.periodo_fin) > ahora,
        )
    ).all()
    premium = len(vivas)

    return Conversion(
        ventana_dias=ventana_dias,
        usuarios=usuarios,
        verificados=verificados,
        activos=activos,
        premium=premium,
        tasa_sobre_usuarios=_tasa(premium, usuarios),
        tasa_sobre_activos=_tasa(premium, activos),
        por_plan={str(plan): sum(1 for s in vivas if s.plan is plan) for plan in PlanPremium},
        altas=_contar(
            session,
            select(func.count()).select_from(Subscription).where(Subscription.creada_en >= desde),
        ),
        # Terminadas dentro de la ventana: la fecha de fin del periodo ya pasada es lo que
        # marca una baja consumada, y no el estado, que puede tardar en llegar.
        bajas=_contar(
            session,
            select(func.count())
            .select_from(Subscription)
            .where(
                Subscription.estado == EstadoSuscripcion.CANCELADA,
                col(Subscription.periodo_fin) >= desde,
                col(Subscription.periodo_fin) <= ahora,
            ),
        ),
        cancelaciones_pendientes=sum(1 for s in vivas if s.cancelar_al_final),
        impagadas=sum(1 for s in vivas if s.estado is EstadoSuscripcion.IMPAGADA),
    )


def _contar(session: Session, consulta) -> int:  # noqa: ANN001
    return session.exec(consulta).one() or 0


def _tasa(parte: int, total: int) -> float:
    """Porcentaje con un decimal. Cero cuando no hay base: dividir entre cero en un panel
    es una excepción que tapa la única cifra que la pantalla tenía que enseñar."""
    if total <= 0:
        return 0.0
    return round(parte * 100 / total, 1)
