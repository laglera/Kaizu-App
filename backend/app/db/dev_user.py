"""Cuenta de desarrollo lista para usar. `python -m app.db.dev_user` (o `make dev-user`).

Idempotente por email, igual que el seed del catálogo: se ejecuta las veces que haga
falta y no duplica nada. Existe porque el seed siembra hábitos pero no usuarios, y sin
esto cada base de datos nueva obliga a pasar por el registro entero antes de poder ver
una sola pantalla con sesión.

La cuenta sale del registro con dos cosas que el alta normal no da:

* **el correo ya verificado**, porque en local el correo de confirmación se escribe en el
  log en vez de enviarse, y buscarlo ahí cada vez es la fricción que este script elimina;
* **el consentimiento de evidencia dado**, porque sin él la cuenta solo puede registrar
  hábitos de texto y la mitad de la app queda fuera de alcance.

Todo lo demás es una cuenta corriente: la contraseña pasa por el mismo `hash_password`
que el registro y los hábitos se crean con el mismo servicio que usa la API, así que lo
que se prueba con ella es el camino real y no una maqueta.

Se niega a ejecutarse con `ENV=production`. Una cuenta con contraseña conocida y correo
autoverificado es exactamente lo que no debe existir en producción, y la comprobación
tiene que estar aquí y no en la disciplina de quien escribe el comando.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, timedelta

from sqlmodel import Session, select

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.security import hash_password
from app.core.time import local_today
from app.db.session import engine
from app.db.types import utcnow
from app.models.habit import HabitTemplate
from app.models.user import User
from app.schemas.habit import HabitFromTemplate
from app.services import habits as habits_service

logger = logging.getLogger(__name__)

EMAIL = "dev@kaizu.local"
USERNAME = "dev"
PASSWORD = "kaizu-dev-1234"
DISPLAY_NAME = "Dev"
TIMEZONE = "Europe/Madrid"
FECHA_NACIMIENTO = date(1995, 6, 15)

# Uno de cada tipo de evidencia: es el mínimo para que el panel de hoy, la subida de
# foto, la de vídeo y la de texto se puedan probar sin configurar nada a mano.
HABITOS = ("correr-30-min", "estiramientos", "gratitud")


def _crear_usuario(session: Session) -> User:
    ahora = utcnow()
    user = User(
        email=EMAIL,
        username=USERNAME,
        password_hash=hash_password(PASSWORD),
        display_name=DISPLAY_NAME,
        timezone=TIMEZONE,
        fecha_nacimiento=FECHA_NACIMIENTO,
        consent_terminos_en=ahora,
        consent_evidencia_en=ahora,
        email_verificado_en=ahora,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _anadir_habitos(session: Session, user: User) -> int:
    """Añade los hábitos del catálogo que la cuenta no tenga ya. Devuelve cuántos entraron."""
    if habits_service.contar_activos(session, user) > 0:
        return 0

    anadidos = []
    for slug in HABITOS:
        plantilla = session.exec(select(HabitTemplate).where(HabitTemplate.slug == slug)).first()
        if plantilla is None:
            logger.warning("El catálogo no tiene la plantilla %s; ejecuta `make seed`", slug)
            continue
        anadidos.append(
            habits_service.crear_desde_template(
                session, user, HabitFromTemplate(template_id=plantilla.id, activar=True)
            )
        )

    # Un hábito activado hoy empieza a contar mañana: es la regla del juego y evita que
    # alguien se apunte cosas a media tarde para cerrar el día. Aquí se retrasa la fecha
    # a ayer a propósito, porque una cuenta de desarrollo que aterriza en un panel vacío
    # y hay que esperar hasta mañana para usar no sirve para lo único que se creó. Es la
    # única regla del juego que este script toca, y solo sobre sus propios hábitos.
    ayer = local_today(user.timezone) - timedelta(days=1)
    for habit in anadidos:
        habit.activo_desde = ayer
        session.add(habit)
    session.commit()

    return len(anadidos)


def main() -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Crea o repone la cuenta de desarrollo")
    parser.add_argument(
        "--reponer-password",
        action="store_true",
        help="Vuelve a poner la contraseña conocida si la cuenta ya existe",
    )
    parser.add_argument(
        "--sin-habitos",
        action="store_true",
        help="No añade hábitos del catálogo a una cuenta recién creada",
    )
    args = parser.parse_args()

    if settings.is_production:
        print(
            "Este script no se ejecuta en producción: crea una cuenta con contraseña "
            "conocida y el correo ya verificado.",
            file=sys.stderr,
        )
        return 1

    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == EMAIL)).first()

        if user is None:
            user = _crear_usuario(session)
            creada = True
        else:
            creada = False
            if args.reponer_password:
                user.password_hash = hash_password(PASSWORD)
                session.add(user)
                session.commit()

        anadidos = 0 if args.sin_habitos else _anadir_habitos(session, user)
        activos = habits_service.contar_activos(session, user)

    estado = "Creada" if creada else "Ya existía"
    print(f"{estado} la cuenta de desarrollo.")
    print(f"  Usuario:    {USERNAME}  (o {EMAIL})")
    print(f"  Contraseña: {PASSWORD}")
    print(f"  Hábitos activos: {activos}" + (f" ({anadidos} nuevos)" if anadidos else ""))
    if not creada and not args.reponer_password:
        print("  Si la contraseña no entra, repónla con: make dev-user args=--reponer-password")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
