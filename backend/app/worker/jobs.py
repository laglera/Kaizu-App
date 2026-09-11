"""Jobs del worker: cierre de día, recordatorios y purga de evidencia.

**Ninguno corre "a medianoche".** Todos barren zonas horarias hora a hora y actúan sobre
los usuarios cuya hora local acaba de cruzar el umbral que a cada uno le corresponde
(DECISIONS.md §3). Un job a una hora fija en UTC serviría a una zona horaria y sería
arbitrario para el resto.

**Todos son idempotentes.** `record_run` con `(job_name, run_key)` es la primera barrera;
el cierre de día tiene además el índice único de `day_close`, y las notificaciones el suyo
de deduplicación. Un despliegue fallido no puede traducirse ni en un día sin daño ni en
daño doble al recuperarse.

**Un usuario que falla no detiene el barrido.** Cada uno se procesa en su propio bloque
`try`: una fila corrupta o un bucket que no responde no puede dejar sin cerrar el día de
todos los demás.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, available_timezones

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core.config import settings
from app.core.time import local_today
from app.db.session import engine
from app.integrations.base import CredencialesRechazadasError
from app.models.enums import AccountStatus, EstadoIntegracion
from app.models.integration import IntegrationAccount
from app.models.scheduler_run import SchedulerRun
from app.models.user import User
from app.services import adaptativo as adaptativo_service
from app.services import dayclose as dayclose_service
from app.services import integraciones as integraciones_service
from app.services import jurado as jurado_service
from app.services import ligas as ligas_service
from app.services import logs as logs_service
from app.services import notifications
from app.services import retention as retention_service
from app.services import retos as retos_service
from app.services import revision_ia as revision_ia_service

logger = logging.getLogger(__name__)


def timezones_at_hour(hora_local: int, now_utc: datetime | None = None) -> list[str]:
    """Zonas horarias cuya hora local es la indicada, en este instante."""
    now_utc = now_utc or datetime.now(UTC)
    return sorted(
        tz for tz in available_timezones() if now_utc.astimezone(ZoneInfo(tz)).hour == hora_local
    )


def timezones_at_cutoff(now_utc: datetime | None = None) -> list[str]:
    """Zonas cuya hora local es la de corte del cierre de día (04:00 por defecto)."""
    return timezones_at_hour(settings.DAY_CLOSE_HOUR_LOCAL, now_utc)


def record_run(
    session: Session, job_name: str, run_key: str, detail: dict | None = None
) -> SchedulerRun | None:
    """Registra una ejecución. Devuelve None si esa clave ya se procesó (idempotencia).

    Es la pieza que impide el daño doble cuando el worker recupera un backlog tras una
    caída, y la que permite re-ejecutar un cierre sin efectos secundarios.
    """
    run = SchedulerRun(job_name=job_name, run_key=run_key, detail=detail)
    try:
        session.add(run)
        session.commit()
    except IntegrityError:
        session.rollback()
        logger.info("Ejecución ya registrada, se omite", extra={"job": job_name, "key": run_key})
        return None
    session.refresh(run)
    return run


def _cerrar_run(session: Session, run: SchedulerRun, detail: dict | None = None) -> None:
    run.finished_at = datetime.now(UTC)
    if detail is not None:
        run.detail = {**(run.detail or {}), **detail}
    session.add(run)
    session.commit()


def _usuarios_en(session: Session, zonas: list[str]) -> list[User]:
    """Usuarios de esas zonas horarias, suspendidos aparte.

    Se consulta con `IN` sobre la columna indexada `timezone`: el barrido horario toca
    unas pocas zonas de las más de seiscientas que existen, y traer la tabla entera para
    filtrar en Python sería recorrer todos los usuarios veinticuatro veces al día.
    """
    if not zonas:
        return []
    return list(
        session.exec(
            select(User).where(col(User.timezone).in_(zonas), col(User.suspendido_en).is_(None))
        )
    )


# --- Cierre de día ---


def close_day(now_utc: datetime | None = None) -> int:
    """Cierra el día de los usuarios que acaban de cruzar su hora de corte.

    Devuelve cuántos días se han cerrado en total. La cifra la usa el log y la prueba de
    humo del despliegue: un worker que dice haber cerrado 0 días con usuarios activos es
    un worker roto que por fuera parece sano.
    """
    zonas = timezones_at_cutoff(now_utc)
    if not zonas:
        return 0

    total = 0
    with Session(engine) as session:
        for user in _usuarios_en(session, zonas):
            hasta = dayclose_service.dia_a_cerrar(user.timezone, now_utc)
            for dia in dayclose_service.dias_pendientes(user, hasta):
                # La clave de idempotencia es por usuario y día: reintentar el barrido
                # entero no reprocesa lo ya hecho, y el backlog de una caída se recupera
                # sin duplicar daño.
                run = record_run(
                    session,
                    dayclose_service.JOB_CIERRE,
                    f"{user.id}:{dia.isoformat()}",
                    {"timezone": user.timezone},
                )
                if run is None:
                    continue
                try:
                    cierre = dayclose_service.cerrar_dia(session, user, dia)
                except Exception:  # noqa: BLE001
                    session.rollback()
                    logger.exception(
                        "Fallo al cerrar el día", extra={"user_id": user.id, "dia": str(dia)}
                    )
                    _cerrar_run(session, run, {"ok": False})
                    # Se corta el bucle de *este* usuario: los días siguientes dependen del
                    # que ha fallado (la racha es una secuencia), y cerrarlos ahora daría
                    # un resultado que no se puede reconstruir después.
                    break
                _cerrar_run(
                    session,
                    run,
                    {"cerrado": cierre is not None, "dia": dia.isoformat()},
                )
                total += 1 if cierre is not None else 0

    logger.info("Cierre de día ejecutado", extra={"zonas": len(zonas), "dias_cerrados": total})
    return total


# --- Recordatorio de hábitos pendientes ---


def remind_pending(now_utc: datetime | None = None) -> int:
    """Avisa a quien le quedan hábitos por registrar hoy (PROJECT.md Fase 2 §8).

    A las 20:00 locales, no a las 23:30: un recordatorio que llega cuando ya no da tiempo
    a hacer nada no es un recordatorio, es un reproche.
    """
    zonas = timezones_at_hour(settings.REMINDER_HOUR_LOCAL, now_utc)
    if not zonas:
        return 0

    enviados = 0
    with Session(engine) as session:
        for user in _usuarios_en(session, zonas):
            if user.estado_cuenta is AccountStatus.BLOQUEADA:
                # Ya tiene su propio aviso de bloqueo; encima recordarle lo que le falta
                # es acumular malas noticias.
                continue
            try:
                hoy = local_today(user.timezone, now_utc)
                habitos = logs_service.habitos_del_dia(session, user, hoy)
                if not habitos:
                    continue
                registrados = logs_service.logs_del_dia(session, user, hoy)
                pendientes = sum(
                    1
                    for h in habitos
                    if (log := registrados.get(h.id)) is None or not log.cuenta_como_cumplido
                )
                if pendientes == 0:
                    continue
                if notifications.habito_pendiente(session, user, hoy, pendientes) is not None:
                    enviados += 1
            except Exception:  # noqa: BLE001
                session.rollback()
                logger.exception("Fallo al recordar pendientes", extra={"user_id": user.id})

    logger.info("Recordatorios enviados", extra={"zonas": len(zonas), "avisos": enviados})
    return enviados


# --- Purga de evidencia caducada ---


def purge_evidence(now_utc: datetime | None = None) -> int:
    """Borra del bucket la evidencia que ha cumplido su retención (ADR-007).

    Sin este job, la retención de 90 días sería una frase en un documento de cumplimiento.
    """
    zonas = timezones_at_hour(settings.PURGE_HOUR_LOCAL, now_utc)
    if not zonas:
        return 0

    borrados = 0
    with Session(engine) as session:
        for user in _usuarios_en(session, zonas):
            try:
                borrados += retention_service.purgar_usuario(
                    session, user, local_today(user.timezone, now_utc)
                )
            except Exception:  # noqa: BLE001
                session.rollback()
                logger.exception("Fallo al purgar evidencia", extra={"user_id": user.id})

    if borrados:
        logger.info("Purga de evidencia", extra={"objetos": borrados})
    return borrados


# --- Jurado caducado (Fase 3) ---


def resolve_jury(now_utc: datetime | None = None) -> int:
    """Aprueba la evidencia que lleva 48 horas esperando el voto del clan.

    A diferencia de los otros tres jobs, este no mira zonas horarias: la caducidad del
    jurado se cuenta en horas desde que se subió la evidencia, no en días locales, así que
    el "hoy" de nadie interviene. Corre cada hora y resuelve lo que haya vencido.

    Sin él, la evidencia de quien tiene compañeros poco activos se quedaría en revisión
    indefinidamente. El silencio del clan no puede ser un veredicto.
    """
    with Session(engine) as session:
        try:
            resueltas = jurado_service.resolver_caducadas(session, now_utc)
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Fallo al resolver el jurado caducado")
            return 0
    return resueltas


# --- Cierre de temporada (Fase 3) ---


def close_season(now_utc: datetime | None = None) -> int:
    """Cierra la temporada semanal vencida: congela la clasificación y mueve divisiones.

    Como `resolve_jury`, no mira zonas horarias: la temporada es la misma semana en UTC
    para todo el mundo, porque dos personas de la misma división tienen que competir en la
    misma ventana o la tabla no compara nada.

    Corre cada hora y no una vez por semana a propósito: si el worker estuvo caído el lunes
    a las 00:00, una tarea semanal esperaría siete días para volver a intentarlo.
    """
    hoy = (now_utc or datetime.now(UTC)).date()
    with Session(engine) as session:
        try:
            movidos = ligas_service.cerrar_vencidas(session, hoy)
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Fallo al cerrar la temporada")
            return 0
    return movidos


# --- Cierre de retos (Fase 3) ---


def close_challenges(now_utc: datetime | None = None) -> int:
    """Cierra los retos cuyo plazo terminó y decide quién ganó.

    No barre zonas horarias como el cierre de día: pasa en UTC, y `cerrar_vencidos` deja
    un día de margen para que el último día del reto haya terminado en todos los husos
    —las fechas del reto son días locales de cada participante—.
    """
    hoy = (now_utc or datetime.now(UTC)).date()
    with Session(engine) as session:
        try:
            return retos_service.cerrar_vencidos(session, hoy)
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Fallo al cerrar los retos vencidos")
            return 0


# --- Ajustes de dificultad sugeridos (Fase 4) ---

JOB_SUGERENCIAS = "suggest_adjustments"


def suggest_adjustments(now_utc: datetime | None = None) -> int:
    """Revisa el histórico y propone subir o bajar el listón (PROJECT.md Fase 4 §1).

    A media mañana y no de madrugada: la propuesta pide una decisión, y una decisión que
    llega mientras se duerme se lee ya vieja junto a doce avisos más.

    **Una vez por semana y persona**, por la clave de idempotencia. El barrido se intenta
    a diario porque las zonas horarias cruzan la hora local en momentos distintos, pero la
    ventana de observación es de tres semanas: recorrer el histórico de todo el mundo cada
    día daría exactamente las mismas propuestas siete veces.
    """
    zonas = timezones_at_hour(settings.SUGGESTION_HOUR_LOCAL, now_utc)
    if not zonas:
        return 0

    propuestas = 0
    with Session(engine) as session:
        for user in _usuarios_en(session, zonas):
            if user.estado_cuenta is AccountStatus.BLOQUEADA:
                # A quien está a 0 de vida no se le propone subir el listón. Lo que
                # necesita es completar un día, no un objetivo más alto.
                continue
            hoy = local_today(user.timezone, now_utc)
            anio, semana, _ = hoy.isocalendar()
            run = record_run(session, JOB_SUGERENCIAS, f"{user.id}:{anio}-W{semana:02d}")
            if run is None:
                continue
            try:
                nuevas = adaptativo_service.generar_para(session, user, hoy)
            except Exception:  # noqa: BLE001
                session.rollback()
                logger.exception("Fallo al sugerir ajustes", extra={"user_id": user.id})
                _cerrar_run(session, run, {"ok": False})
                continue
            propuestas += len(nuevas)
            _cerrar_run(session, run, {"propuestas": len(nuevas)})

    if propuestas:
        logger.info("Ajustes sugeridos", extra={"zonas": len(zonas), "propuestas": propuestas})
    return propuestas


# --- Sincronización de integraciones (Fase 4) ---


def sync_integrations(now_utc: datetime | None = None) -> int:
    """Trae las actividades nuevas de quien tenga un servicio conectado.

    **No mira zonas horarias**, a diferencia del cierre de día: una carrera se registra en
    el día local de quien la hizo, y eso ya lo resuelve el servicio. Lo que importa aquí es
    la frecuencia —cada hora— porque el valor de esto es que el hábito aparezca marcado
    poco después de terminar de correr, no al día siguiente.

    Sin credenciales de proveedor no hace nada y no falla: la integración es opcional, y un
    worker que reviente cada hora porque falta una variable de entorno es peor que una
    función que no está.
    """
    if not integraciones_service.disponible():
        return 0

    registros = 0
    with Session(engine) as session:
        cuentas = session.exec(
            select(IntegrationAccount).where(
                IntegrationAccount.estado == EstadoIntegracion.CONECTADA
            )
        )
        for cuenta in list(cuentas):
            user = session.get(User, cuenta.user_id)
            if user is None or user.suspendido_en is not None:
                continue
            try:
                registros += len(integraciones_service.sincronizar(session, user))
            except CredencialesRechazadasError:
                # El servicio ya la ha marcado como caducada y ha avisado. Aquí solo se
                # pasa a la siguiente: una conexión rota no puede parar el barrido.
                logger.info("Integración caducada", extra={"user_id": user.id})
            except Exception:  # noqa: BLE001
                session.rollback()
                logger.exception("Fallo al sincronizar", extra={"user_id": cuenta.user_id})

    if registros:
        logger.info("Hábitos verificados por integración", extra={"registros": registros})
    return registros


# --- Plausibilidad de la evidencia (Fase 4) ---


def check_plausibility(now_utc: datetime | None = None) -> int:
    """Pasa por el verificador la evidencia con foto del día que aún no tiene dictamen.

    Como `resolve_jury`, no mira zonas horarias: el filtro por día local lo hace el
    servicio usuario a usuario. Corre cada hora y no en la subida a propósito —una llamada
    de visión son segundos, y el bucle central del producto no puede esperar a un tercero
    que además puede estar caído (ADR-026)—.

    Sin backend configurado no hace nada, sin coste y sin error.

    Acepta `now_utc` y no lo usa, como `sync_integrations`: la firma común es lo que
    permite que el planificador y el disparador externo (ADR-041) los llamen a todos
    igual, sin una excepción que recordar.
    """
    with Session(engine) as session:
        try:
            return revision_ia_service.revisar_pendientes(session)
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Fallo al revisar la plausibilidad")
            return 0


# --- Latido ---


def heartbeat(now_utc: datetime | None = None) -> None:
    """Señal de vida del worker: demuestra worker -> DB -> registro idempotente.

    Se mantiene desde la Fase 0 porque es lo que distingue "el worker está caído" de "hoy
    no había nada que cerrar", y esas dos cosas se ven igual desde fuera.

    Acepta el instante como argumento —igual que el resto de jobs— porque el disparador
    externo (ADR-041) marca así las horas que recupera: la fila de una hora pasada dice
    que esa hora quedó cubierta, no que el latido ocurriera entonces.
    """
    now = now_utc or datetime.now(UTC)
    run_key = now.strftime("%Y-%m-%dT%H")
    with Session(engine) as session:
        run = record_run(
            session,
            job_name="heartbeat",
            run_key=run_key,
            detail={"timezones_at_cutoff": len(timezones_at_cutoff(now))},
        )
        if run is None:
            return
        _cerrar_run(session, run)
    logger.info("Heartbeat ejecutado", extra={"run_key": run_key})
