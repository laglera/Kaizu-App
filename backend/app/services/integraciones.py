"""Conectar un servicio externo, traerse lo que hay y convertirlo en registros del día.

Aquí está todo lo que `integrations/strava.py` no sabe: de quién es la cuenta, qué hábito
espera qué, y qué significa que una carrera de ayer cumpla el criterio.

**La actividad importada es evidencia de pleno derecho, no un atajo.** Un hábito verificado
por Strava se registra con `EvidenceType.DISPOSITIVO` y es la única evidencia del sistema
que su autor no puede fabricar: la aporta un tercero con marca de tiempo. Por eso no pasa
por el jurado del clan ni por la detección de fotos repetidas —no hay foto que repetir— y
por eso no se le aplica ninguna penalización de XP.

**Solo se registra el día en curso.** Una actividad de hace tres días llega cuando ese día
ya se cerró, y reabrirlo reescribiría HP y racha hacia atrás (ADR-016). Se guarda igual
—queda en el historial de actividades— pero no genera registro. Es la misma razón por la
que la sincronización no recupera meses de histórico.

**Nadie queda registrado sin enterarse.** Cada registro automático genera su aviso: el
sistema puede marcar un hábito por ti, pero no en silencio.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core import crypto, scoring, security
from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.time import local_game_date, local_today
from app.db.types import utcnow
from app.integrations import strava
from app.integrations.base import (
    ActividadExterna,
    Credenciales,
    CredencialesRechazadasError,
    IntegracionError,
)
from app.models.enums import (
    EstadoIntegracion,
    EvidenceType,
    IntegrationProvider,
    LogStatus,
    MetricaExterna,
    ModerationFlag,
)
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.integration import ExternalActivity, IntegrationAccount
from app.models.user import User
from app.services import notifications

logger = logging.getLogger(__name__)

# Cuánto se refresca el token antes de que caduque de verdad. Un margen de cinco minutos
# evita el caso tonto de comprobar que vale, tardar en la petición y que caduque en medio.
MARGEN_REFRESCO = timedelta(minutes=5)

# Cuántos días hacia atrás se piden como mucho en una sincronización. Tres días cubren un
# worker caído un fin de semana; pedir más solo trae actividades de días ya cerrados, que
# no se pueden registrar de todas formas.
DIAS_DE_MARGEN = 3


def disponible() -> bool:
    """Si la aplicación puede ofrecer conexiones ahora mismo.

    Hacen falta las dos cosas: las credenciales del proveedor y la clave con la que se
    cifran los tokens. Sin cifrado no se conecta nada, aunque Strava esté configurado: es
    preferible no ofrecer la función a guardar credenciales de terceros en claro.
    """
    return strava.activo() and crypto.disponible()


# --- Consultas ---


def cuenta_de(
    session: Session, user: User, proveedor: IntegrationProvider = IntegrationProvider.STRAVA
) -> IntegrationAccount | None:
    return session.exec(
        select(IntegrationAccount).where(
            IntegrationAccount.user_id == user.id, IntegrationAccount.proveedor == proveedor
        )
    ).first()


def actividades_recientes(session: Session, user: User, limite: int = 20) -> list[ExternalActivity]:
    return list(
        session.exec(
            select(ExternalActivity)
            .where(ExternalActivity.user_id == user.id)
            .order_by(col(ExternalActivity.comienzo).desc())
            .limit(limite)
        )
    )


# --- Conexión ---


def url_de_autorizacion(user: User, redirect_uri: str) -> str:
    """El enlace al que mandar a la persona, con un `state` firmado.

    El `state` es un JWT de vida corta con el id del usuario dentro. No es decoración: sin
    él, cualquiera podría hacer que el `code` de su propia cuenta de Strava se canjeara
    contra la sesión de otra persona, que es el CSRF clásico de OAuth.
    """
    _exigir_disponible()
    return strava.url_de_autorizacion(
        state=security.create_token(str(user.id), "access"), redirect_uri=redirect_uri
    )


def usuario_del_state(session: Session, state: str) -> User:
    claims = security.decode_token(state, "access")
    if claims is None:
        raise BadRequestError(
            "La autorización ha caducado. Vuelve a intentarlo.", code="state_invalido"
        )
    user = session.get(User, int(claims["sub"]))
    if user is None:
        raise NotFoundError("Esa cuenta no existe", code="usuario_no_encontrado")
    return user


def conectar(session: Session, user: User, code: str, redirect_uri: str) -> IntegrationAccount:
    """Canjea el código de autorización y guarda la conexión.

    Volver a conectar sobrescribe la fila en lugar de crear otra. Si la cuenta externa es
    distinta de la que había, se olvida lo importado antes: son las actividades de otra
    persona, y dejarlas mezcladas convertiría el historial en algo que no se puede
    explicar.
    """
    _exigir_disponible()
    try:
        credenciales = strava.canjear_codigo(code, redirect_uri)
    except IntegracionError as exc:
        raise BadRequestError(
            "No hemos podido conectar con Strava. Inténtalo otra vez.", code="conexion_fallida"
        ) from exc

    cuenta = cuenta_de(session, user) or IntegrationAccount(
        user_id=user.id,
        proveedor=IntegrationProvider.STRAVA,
        cuenta_externa_id=credenciales.cuenta_externa_id,
        access_token_cifrado="",
        refresh_token_cifrado="",
        expira_en=credenciales.expira_en,
    )
    if cuenta.id is not None and cuenta.cuenta_externa_id != credenciales.cuenta_externa_id:
        _olvidar_actividades(session, user)
        cuenta.sincronizado_hasta = None

    cuenta.cuenta_externa_id = credenciales.cuenta_externa_id
    cuenta.estado = EstadoIntegracion.CONECTADA
    cuenta.conectada_en = utcnow()
    _guardar_credenciales(cuenta, credenciales)

    session.add(cuenta)
    session.commit()
    session.refresh(cuenta)
    logger.info("Integración conectada", extra={"user_id": user.id, "proveedor": "strava"})
    return cuenta


def desconectar(session: Session, user: User) -> None:
    """Revoca el permiso y borra la conexión, con sus actividades.

    Las actividades sí se borran, a diferencia de casi todo lo demás en este producto:
    son datos de un servicio del que la persona acaba de irse, y conservarlos "por si
    vuelve" sería quedarse con lo que ha pedido retirar. Los registros que generaron se
    quedan —son suyos, y su histórico tiene que seguir cuadrando—, solo pierden el enlace
    a la actividad de origen.
    """
    cuenta = cuenta_de(session, user)
    if cuenta is None:
        raise NotFoundError("No tienes Strava conectado", code="integracion_no_encontrada")

    token = crypto.descifrar(cuenta.access_token_cifrado)
    if token:
        try:
            strava.desconectar(token)
        except IntegracionError:
            # Que Strava no conteste no puede impedir que aquí se olvide la conexión: lo
            # contrario dejaría a alguien atrapado con una integración que quiere quitar.
            logger.warning("Strava no aceptó la revocación", extra={"user_id": user.id})

    _olvidar_actividades(session, user)
    session.delete(cuenta)
    session.commit()
    logger.info("Integración desconectada", extra={"user_id": user.id})


def _olvidar_actividades(session: Session, user: User) -> None:
    for actividad in session.exec(
        select(ExternalActivity).where(ExternalActivity.user_id == user.id)
    ):
        session.delete(actividad)
    session.commit()


def _guardar_credenciales(cuenta: IntegrationAccount, credenciales: Credenciales) -> None:
    cuenta.access_token_cifrado = crypto.cifrar(credenciales.access_token)
    cuenta.refresh_token_cifrado = crypto.cifrar(credenciales.refresh_token)
    cuenta.expira_en = credenciales.expira_en
    if credenciales.scope:
        cuenta.scope = credenciales.scope


def _access_token(session: Session, cuenta: IntegrationAccount) -> str:
    """El token vivo, refrescándolo si hace falta.

    Marca la conexión como caducada —y avisa— cuando el refresco ya no es posible. Es el
    único sitio donde eso puede detectarse, y detectarlo sin contarlo dejaría a la persona
    creyendo que su hábito se sigue verificando solo.
    """
    if cuenta.expira_en - MARGEN_REFRESCO > utcnow():
        token = crypto.descifrar(cuenta.access_token_cifrado)
        if token:
            return token

    refresco = crypto.descifrar(cuenta.refresh_token_cifrado)
    if refresco is None:
        _marcar_caducada(session, cuenta)
        raise CredencialesRechazadasError("La credencial guardada ya no se puede descifrar")

    try:
        credenciales = strava.refrescar(refresco)
    except CredencialesRechazadasError:
        _marcar_caducada(session, cuenta)
        raise

    if not credenciales.cuenta_externa_id:
        credenciales = Credenciales(
            access_token=credenciales.access_token,
            refresh_token=credenciales.refresh_token,
            expira_en=credenciales.expira_en,
            cuenta_externa_id=cuenta.cuenta_externa_id,
            scope=credenciales.scope,
        )
    _guardar_credenciales(cuenta, credenciales)
    session.add(cuenta)
    session.commit()
    return credenciales.access_token


def _marcar_caducada(session: Session, cuenta: IntegrationAccount) -> None:
    if cuenta.estado is EstadoIntegracion.CADUCADA:
        return
    cuenta.estado = EstadoIntegracion.CADUCADA
    session.add(cuenta)
    session.commit()
    usuario = session.get(User, cuenta.user_id)
    if usuario is not None:
        notifications.integracion_caducada(session, usuario, "Strava")


# --- Sincronización ---


def sincronizar(session: Session, user: User) -> list[HabitLog]:
    """Trae lo nuevo, lo guarda y registra los hábitos que se cumplan con ello.

    Devuelve los registros creados, que es lo que la pantalla necesita para decir "hemos
    marcado tu carrera" en vez de un "sincronizado" que no dice nada.
    """
    cuenta = cuenta_de(session, user)
    if cuenta is None:
        raise NotFoundError("No tienes Strava conectado", code="integracion_no_encontrada")
    if not disponible():
        raise ConflictError("Las integraciones no están configuradas", code="integracion_inactiva")

    desde = cuenta.sincronizado_hasta or (utcnow() - timedelta(days=DIAS_DE_MARGEN))
    # Siempre con solape hacia atrás: una actividad puede aparecer en Strava minutos
    # después de haber empezado, y pedir "desde la última vez" exacta se la saltaría. La
    # restricción única de `external_activity` es la que hace que el solape sea gratis.
    desde = min(desde, utcnow() - timedelta(hours=1))

    token = _access_token(session, cuenta)
    actividades = strava.listar_actividades(token, desde, limite=50)

    cuenta.ultima_sync_en = utcnow()
    cuenta.sincronizado_hasta = utcnow()
    session.add(cuenta)
    session.commit()

    creados: list[HabitLog] = []
    for actividad in actividades:
        guardada = _guardar_actividad(session, user, actividad)
        if guardada is None:
            continue
        log = _registrar_si_cumple(session, user, guardada)
        if log is not None:
            creados.append(log)
    return creados


def _guardar_actividad(
    session: Session, user: User, actividad: ActividadExterna
) -> ExternalActivity | None:
    """Guarda la actividad. `None` si ya estaba: no es un error, es el solape haciendo su
    trabajo."""
    fila = ExternalActivity(
        user_id=user.id,
        proveedor=IntegrationProvider.STRAVA,
        externa_id=actividad.externa_id,
        nombre=actividad.nombre,
        deporte=actividad.deporte,
        comienzo=actividad.comienzo,
        fecha_local=local_game_date(actividad.comienzo, user.timezone),
        duracion_segundos=actividad.duracion_segundos,
        distancia_metros=actividad.distancia_metros,
    )
    try:
        session.add(fila)
        session.commit()
    except IntegrityError:
        session.rollback()
        return None
    session.refresh(fila)
    return fila


# --- De actividad a registro ---


def _registrar_si_cumple(
    session: Session, user: User, actividad: ExternalActivity
) -> HabitLog | None:
    hoy = local_today(user.timezone)
    if actividad.fecha_local != hoy:
        # Día ya cerrado: se conserva la actividad, no se registra nada (ADR-016).
        return None

    for habit in _habitos_verificables(session, user, hoy):
        if not cumple(habit, actividad):
            continue
        log = _crear_log(session, user, habit, actividad)
        if log is not None:
            return log
    return None


def _habitos_verificables(session: Session, user: User, hoy) -> list[Habit]:  # noqa: ANN001
    habitos = session.exec(
        select(Habit).where(
            Habit.user_id == user.id,
            col(Habit.archivado_en).is_(None),
            col(Habit.verificacion_fuente).is_not(None),
        )
    )
    return [h for h in habitos if h.verificacion_activa and h.cuenta_el_dia(hoy)]


def cumple(habit: Habit, actividad: ExternalActivity) -> bool:
    """Si esta actividad demuestra este hábito.

    Función aparte y pública porque es la regla que la interfaz tiene que poder explicar:
    "carrera de al menos 30 minutos" es lo que se enseña al configurarlo, y lo que se
    comprueba aquí tiene que ser exactamente eso.
    """
    if not habit.verificacion_activa:
        return False
    if habit.verificacion_deporte and habit.verificacion_deporte != actividad.deporte:
        return False

    if habit.verificacion_metrica is MetricaExterna.DURACION:
        return actividad.duracion_minutos >= habit.verificacion_minimo
    distancia = actividad.distancia_km
    return distancia is not None and distancia >= habit.verificacion_minimo


def _crear_log(
    session: Session, user: User, habit: Habit, actividad: ExternalActivity
) -> HabitLog | None:
    """Registra el hábito con la actividad como evidencia. `None` si ya estaba registrado.

    El XP es el de siempre: misma fórmula, misma dificultad, mismo bonus de racha. No hay
    descuento por venir de un dispositivo, y no lo hay porque esta evidencia es más difícil
    de falsear que una foto, no menos.
    """
    log = HabitLog(
        habit_id=habit.id,
        user_id=user.id,
        fecha_local=actividad.fecha_local,
        tipo_evidencia=EvidenceType.DISPOSITIVO,
        evidencia_texto=_descripcion(actividad),
        valor_metrica=_valor_metrica(habit, actividad),
        estado=LogStatus.APROBADO,
        motivo_revision=ModerationFlag.NINGUNA,
        xp_otorgado=scoring.xp_por_habito(habit.dificultad, user.racha_actual),
    )
    try:
        session.add(log)
        session.commit()
    except IntegrityError:
        # Ya había registro de ese hábito hoy: lo hizo la persona a mano antes de que
        # llegara la sincronización, y el suyo manda.
        session.rollback()
        return None

    session.refresh(log)
    actividad.habit_log_id = log.id
    session.add(actividad)
    session.commit()

    _otorgar_xp(session, user, log.xp_otorgado)
    notifications.habito_verificado(session, user, habit.nombre, _descripcion(actividad))
    logger.info(
        "Hábito verificado por integración",
        extra={"user_id": user.id, "habit_id": habit.id, "actividad": actividad.externa_id},
    )
    return log


def _descripcion(actividad: ExternalActivity) -> str:
    """La evidencia en una línea legible: es lo que se ve en el día y en la boleta."""
    partes = [actividad.nombre, f"{actividad.duracion_minutos.quantize(Decimal(1))} min"]
    if actividad.distancia_km:
        partes.append(f"{actividad.distancia_km} km")
    return " · ".join(partes)[:1000]


def _valor_metrica(habit: Habit, actividad: ExternalActivity) -> Decimal | None:
    """El valor que va a la boleta, en la unidad que mide el hábito."""
    if not habit.metrica_nombre:
        return None
    if habit.verificacion_metrica is MetricaExterna.DISTANCIA:
        return actividad.distancia_km
    return actividad.duracion_minutos


def _otorgar_xp(session: Session, user: User, xp: int) -> None:
    """Mismo efecto que registrar a mano. Se delega en el servicio de registro para no
    tener dos sitios que suban de nivel y repartan monedas."""
    from app.services import logs as logs_service

    logs_service.otorgar_xp(session, user, xp)


# --- Configuración por hábito ---


def configurar_verificacion(
    session: Session,
    user: User,
    habit: Habit,
    *,
    deporte: str | None,
    metrica: MetricaExterna,
    minimo: Decimal,
) -> Habit:
    """Deja un hábito verificándose solo con las actividades importadas."""
    if cuenta_de(session, user) is None:
        raise ConflictError(
            "Conecta Strava antes de verificar un hábito con él", code="integracion_no_conectada"
        )
    if minimo <= 0:
        raise BadRequestError("El mínimo tiene que ser mayor que cero", code="minimo_invalido")

    habit.verificacion_fuente = IntegrationProvider.STRAVA
    habit.verificacion_deporte = (deporte or "").strip() or None
    habit.verificacion_metrica = metrica
    habit.verificacion_minimo = minimo
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


def quitar_verificacion(session: Session, habit: Habit) -> Habit:
    habit.verificacion_fuente = None
    habit.verificacion_deporte = None
    habit.verificacion_metrica = None
    habit.verificacion_minimo = None
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return habit


def _exigir_disponible() -> None:
    if not disponible():
        raise ConflictError(
            "Las integraciones no están configuradas en este servidor",
            code="integracion_inactiva",
        )


def redirect_uri() -> str:
    """A dónde vuelve Strava tras la autorización: una pantalla del frontend, no la API.

    El navegador está en el frontend y la sesión vive en sus cookies; devolver el código a
    la API dejaría a la persona en una respuesta JSON sin sesión con la que seguir.
    """
    return f"{settings.FRONTEND_ORIGIN}/conexiones/strava"
