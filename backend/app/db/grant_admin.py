"""Concede o retira el permiso de moderación. `python -m app.db.grant_admin <email>`.

No hay endpoint equivalente, y es deliberado (ver `routers/admin.py`): un endpoint que
otorga administradores es una superficie que alguien puede llamar por error o forzar. El
coste de no tenerlo es ejecutar este script las dos veces al año que haga falta.
"""

from __future__ import annotations

import argparse
import sys

from sqlmodel import Session, select

from app.core.logging import setup_logging
from app.db.session import engine
from app.models.user import User


def main() -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Concede o retira el permiso de moderación")
    parser.add_argument("email", help="Correo de la cuenta")
    parser.add_argument(
        "--revocar", action="store_true", help="Retira el permiso en lugar de concederlo"
    )
    args = parser.parse_args()

    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == args.email.strip().lower())).first()
        if user is None:
            print(f"No hay ninguna cuenta con el correo {args.email}", file=sys.stderr)
            return 1
        user.es_admin = not args.revocar
        session.add(user)
        session.commit()
        estado = "retirado" if args.revocar else "concedido"
        print(f"Permiso de moderación {estado} a {user.username} <{user.email}>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
