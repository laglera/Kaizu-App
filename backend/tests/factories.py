"""Factories de datos de prueba.

Se prefieren funciones sobre `factory.Factory` para los modelos con reglas: crear un
usuario implica hashear la contraseña y crear un hábito implica pasar por el servicio si
se quiere que respete el cooldown. Una factory que salte esas reglas produce filas que la
aplicación nunca generaría, y los tests dejan de decir nada sobre el sistema real.
"""

from datetime import UTC, date, datetime

import factory
from sqlmodel import Session

from app.core.security import hash_password
from app.models.enums import Difficulty, EvidenceType, Frequency
from app.models.habit import TODOS_LOS_DIAS, Habit
from app.models.scheduler_run import SchedulerRun
from app.models.user import User

PASSWORD_DE_PRUEBA = "contrasena-larga-123"


class SchedulerRunFactory(factory.Factory):
    class Meta:
        model = SchedulerRun

    job_name = "heartbeat"
    run_key = factory.Sequence(lambda n: f"2026-01-01T{n:02d}")
    started_at = factory.LazyFunction(lambda: datetime.now(UTC))
    ok = True
    detail = None


_contador = {"n": 0}


def crear_usuario(
    session: Session,
    *,
    email: str | None = None,
    username: str | None = None,
    password: str = PASSWORD_DE_PRUEBA,
    timezone: str = "Europe/Madrid",
    verificado: bool = True,
) -> User:
    _contador["n"] += 1
    n = _contador["n"]
    ahora = datetime.now(UTC)
    user = User(
        email=email or f"persona{n}@ejemplo.es",
        username=username or f"persona{n}",
        password_hash=hash_password(password),
        display_name=f"Persona {n}",
        timezone=timezone,
        fecha_nacimiento=date(1995, 6, 15),
        consent_terminos_en=ahora,
        consent_evidencia_en=ahora,
        email_verificado_en=ahora if verificado else None,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def crear_habito(
    session: Session,
    user: User,
    *,
    nombre: str = "Leer 20 páginas",
    activo: bool = False,
    activo_desde: date | None = None,
    inactivo_desde: date | None = None,
    cambio_activacion_en: datetime | None = None,
    dias_programados: int = TODOS_LOS_DIAS,
) -> Habit:
    habit = Habit(
        user_id=user.id,
        nombre=nombre,
        criterio_exito="20 páginas de un libro",
        tipo_evidencia=EvidenceType.FOTO,
        dificultad=Difficulty.FACIL,
        frecuencia=Frequency.DIARIO,
        dias_programados=dias_programados,
        activo=activo,
        activo_desde=activo_desde,
        inactivo_desde=inactivo_desde,
        cambio_activacion_en=cambio_activacion_en,
    )
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit
