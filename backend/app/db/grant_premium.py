"""Concede premium a mano. `python -m app.db.grant_premium <email> [--dias 30]`.

Para desarrollar y para dar la cara. Dos usos, los dos legítimos:

1. **Desarrollo.** Las pantallas de premium tienen que poder construirse en un portátil
   sin claves de Stripe, igual que el push funciona sin VAPID y Sentry sin DSN.
2. **Soporte.** Cuando algo se rompe y hay que compensar a alguien, la respuesta no puede
   ser "vuelve a pagar". Esto lo arregla en un comando y deja rastro en el log.

No hay endpoint equivalente y no lo habrá, por lo mismo que `grant_admin`: una ruta que
regala suscripciones es una ruta que alguien puede forzar. La fila que crea no tiene
identificadores de Stripe —no hay nada que cobrar— y por eso el portal de facturación no
se le ofrece a quien la tenga: no habría facturas que enseñar.
"""

from __future__ import annotations

import argparse
import sys
from datetime import timedelta

from sqlmodel import Session, select

from app.core.logging import setup_logging
from app.db.session import engine
from app.db.types import utcnow
from app.models.enums import EstadoSuscripcion, PlanPremium
from app.models.subscription import Subscription
from app.models.user import User
from app.services import premium as premium_service

# Prefijo reconocible: quien mire la tabla tiene que distinguir de un vistazo una
# suscripción de cortesía de una que Stripe está cobrando de verdad.
CLIENTE_CORTESIA = "cortesia"


def main() -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Concede o retira premium a una cuenta")
    parser.add_argument("email", help="Correo de la cuenta")
    parser.add_argument("--dias", type=int, default=30, help="Duración en días (por defecto 30)")
    parser.add_argument(
        "--revocar", action="store_true", help="Termina el premium en lugar de concederlo"
    )
    args = parser.parse_args()

    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == args.email.strip().lower())).first()
        if user is None:
            print(f"No hay ninguna cuenta con el correo {args.email}", file=sys.stderr)
            return 1

        suscripcion = premium_service.suscripcion_de(session, user)
        if suscripcion is not None and suscripcion.stripe_subscription_id:
            print(
                "Esa cuenta tiene una suscripción de Stripe en curso: gestiónala desde "
                "Stripe, no desde aquí, o el próximo aviso de la pasarela pisará esto.",
                file=sys.stderr,
            )
            return 1

        if suscripcion is None:
            suscripcion = Subscription(
                user_id=user.id, stripe_customer_id=f"{CLIENTE_CORTESIA}:{user.id}"
            )

        if args.revocar:
            suscripcion.estado = EstadoSuscripcion.CANCELADA
            suscripcion.periodo_fin = utcnow()
        else:
            suscripcion.estado = EstadoSuscripcion.ACTIVA
            suscripcion.plan = PlanPremium.MENSUAL
            suscripcion.periodo_fin = utcnow() + timedelta(days=args.dias)
        suscripcion.cancelar_al_final = False

        session.add(suscripcion)
        session.commit()

        if args.revocar:
            print(f"Premium retirado a {user.username} <{user.email}>")
        else:
            print(
                f"Premium concedido a {user.username} <{user.email}> "
                f"hasta {suscripcion.periodo_fin:%d/%m/%Y}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
