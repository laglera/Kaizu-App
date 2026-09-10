"""Factories de datos de prueba.

Se prefieren funciones sobre `factory.Factory` para los modelos con reglas: crear un
usuario implica hashear la contraseña y crear un hábito implica pasar por el servicio si
se quiere que respete el cooldown. Una factory que salte esas reglas produce filas que la
aplicación nunca generaría, y los tests dejan de decir nada sobre el sistema real.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import factory
from sqlmodel import Session

from app.core.security import hash_password, hash_token
from app.core.time import local_today
from app.models.buddy import Buddy
from app.models.clan import Clan, ClanMember
from app.models.enums import (
    BuddyStatus,
    ClanRole,
    Difficulty,
    EstadoSuscripcion,
    EvidenceType,
    Frequency,
    LogStatus,
    PlanPremium,
)
from app.models.habit import TODOS_LOS_DIAS, Habit
from app.models.habit_log import HabitLog
from app.models.scheduler_run import SchedulerRun
from app.models.subscription import Subscription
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


def hacer_premium(
    session: Session,
    user: User,
    *,
    dias: int = 30,
    estado: EstadoSuscripcion = EstadoSuscripcion.ACTIVA,
    plan: PlanPremium = PlanPremium.MENSUAL,
    cancelar_al_final: bool = False,
) -> Subscription:
    """Una suscripción como la que dejaría el webhook de Stripe.

    Se escribe la fila y no se llama a ningún servicio a propósito: en producción esto lo
    crea la pasarela, y una factory que pasara por un servicio inventaría un camino que la
    aplicación no tiene. `dias` negativo produce una suscripción caducada, que es el caso
    que más importa probar.
    """
    suscripcion = Subscription(
        user_id=user.id,
        stripe_customer_id=f"cus_prueba{user.id}",
        stripe_subscription_id=f"sub_prueba{user.id}",
        plan=plan,
        estado=estado,
        periodo_fin=datetime.now(UTC) + timedelta(days=dias),
        cancelar_al_final=cancelar_al_final,
    )
    session.add(suscripcion)
    session.commit()
    session.refresh(suscripcion)
    return suscripcion


def crear_habito(
    session: Session,
    user: User,
    *,
    nombre: str = "Leer 20 páginas",
    tipo_evidencia: EvidenceType = EvidenceType.FOTO,
    dificultad: Difficulty = Difficulty.FACIL,
    metrica_nombre: str | None = None,
    metrica_unidad: str | None = None,
    meta_metrica: Decimal | None = None,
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
        tipo_evidencia=tipo_evidencia,
        dificultad=dificultad,
        metrica_nombre=metrica_nombre,
        metrica_unidad=metrica_unidad,
        meta_metrica=meta_metrica,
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


def crear_log(
    session: Session,
    user: User,
    habit: Habit,
    *,
    fecha_local: date | None = None,
    estado: LogStatus = LogStatus.APROBADO,
    valor_metrica: Decimal | None = None,
    evidencia_hash: str | None = None,
    xp_otorgado: int = 10,
) -> HabitLog:
    """Un registro ya hecho. Se inserta directo y no por el servicio: los tests del cierre
    de día necesitan poder colocar logs en días pasados, cosa que el servicio prohíbe.

    Por defecto, el día local del usuario y no el de la máquina: es con el que comparan
    los servicios, y los dos no coinciden en el CI —que corre en UTC— entre las 00:00 y
    las 02:00 de Madrid."""
    log = HabitLog(
        habit_id=habit.id,
        user_id=user.id,
        fecha_local=fecha_local or local_today(user.timezone),
        tipo_evidencia=habit.tipo_evidencia,
        evidencia_texto="hecho" if habit.tipo_evidencia == EvidenceType.TEXTO else None,
        evidencia_key="evidence/x/y.jpg" if habit.tipo_evidencia == EvidenceType.FOTO else None,
        evidencia_hash=evidencia_hash,
        valor_metrica=valor_metrica,
        estado=estado,
        xp_otorgado=xp_otorgado,
    )
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


def emparejar(session: Session, uno: User, otro: User) -> Buddy:
    """Deja a dos usuarios ya emparejados, saltándose el enlace de invitación."""
    relacion = Buddy(
        solicitante_id=uno.id,
        invitado_id=otro.id,
        estado=BuddyStatus.ACEPTADA,
        codigo_hash=hash_token(f"pareja-{uno.id}-{otro.id}"),
        expira_en=datetime.now(UTC) + timedelta(days=1),
        aceptada_en=datetime.now(UTC),
    )
    session.add(relacion)
    session.commit()
    session.refresh(relacion)
    return relacion


def crear_clan(session: Session, lider: User, *, nombre: str = "Los madrugadores") -> Clan:
    """Un clan ya fundado con su líder dentro, saltándose el enlace de invitación."""
    clan = Clan(
        nombre=nombre,
        fundador_id=lider.id,
        codigo_hash=hash_token(f"clan-{lider.id}-{nombre}"),
    )
    session.add(clan)
    session.commit()
    session.refresh(clan)
    session.add(ClanMember(clan_id=clan.id, user_id=lider.id, rol=ClanRole.LIDER))
    session.commit()
    return clan


def meter_en_clan(session: Session, clan: Clan, user: User) -> ClanMember:
    """Añade a alguien al clan sin pasar por el código, para montar el escenario."""
    membresia = ClanMember(clan_id=clan.id, user_id=user.id, rol=ClanRole.MIEMBRO)
    session.add(membresia)
    session.commit()
    session.refresh(membresia)
    return membresia
