"""Moderación de evidencia: detección automática, reportes y acciones de administración.

DECISIONS.md §6.3 separa dos cosas que es fácil confundir:

- **Detectar trampas** — la misma foto subida cada día. Se resuelve con el pHash y es la
  parte que sí funciona sin depender de nadie.
- **Moderar contenido** — que lo que sube alguien no sea algo que su compañero no debería
  recibir. Eso pide un clasificador entrenado (Rekognition, Cloudflare Images, Hive), y
  aquí queda como una función con un backend `noop` y su punto de conexión escrito.

**Por qué el clasificador no se implementa en esta fase**: los tres proveedores son de
pago y por volumen, ninguno se puede probar sin una cuenta contratada, y elegir mal
significa reescribir la integración. Lo que sí es irreversible —y por eso está hecho— es
guardar el pHash de cada evidencia desde el primer día: la evidencia se borra a los 90
días y ese dato no se puede recuperar después. El resto es enchufar un cliente HTTP en
`clasificar_contenido()`.

**Rechazar una evidencia no reabre el día cerrado.** Se revierte el XP y se avisa, pero el
HP y la racha de ese día quedan como quedaron. Recalcularlos obligaría a recalcular en
cascada todos los días posteriores —la racha y el nivel dependen de la secuencia—, y un
usuario al que se le mueve el nivel una semana después no entiende qué ha pasado.
"""

from __future__ import annotations

import logging

from sqlmodel import Session, col, func, select

from app.core import game
from app.core.config import settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.media import distancia_hamming
from app.db.types import utcnow
from app.models.enums import LogStatus, ModerationFlag, ReportReason, ReportStatus
from app.models.habit_log import HabitLog
from app.models.report import EvidenceReport
from app.models.user import User
from app.services import notifications
from app.storage import client as storage

logger = logging.getLogger(__name__)


# --- Detección automática en la subida ---


def clasificar_contenido(datos: bytes, content_type: str) -> ModerationFlag:
    """Clasificación de contenido explícito. Punto de conexión del proveedor externo.

    El backend `noop` deja pasar todo. Implementar uno real es añadir una rama aquí y una
    variable de entorno: el resto del sistema ya trata `ModerationFlag.CONTENIDO` como
    cualquier otro motivo de revisión.
    """
    if settings.MODERATION_BACKEND == "noop":
        return ModerationFlag.NINGUNA
    raise NotImplementedError(
        f"Backend de moderación no implementado: {settings.MODERATION_BACKEND}"
    )


def buscar_reutilizada(session: Session, user: User, phash: str | None) -> HabitLog | None:
    """Evidencia anterior del mismo usuario cuya huella coincide con la nueva.

    Se compara solo contra el propio histórico y no contra el de todo el mundo: dos
    personas distintas fotografiando la misma portada de libro no están haciendo trampa,
    y el coste de comparar contra la tabla entera crece con cada usuario que se registra.

    La comparación es por distancia de Hamming y no por igualdad porque recomprimir o
    recortar ligeramente una foto cambia el hash sin cambiar la imagen. El primer filtro
    por prefijo no sustituye a la distancia: acota cuántas filas hay que traerse.
    """
    if phash is None:
        return None
    candidatos = session.exec(
        select(HabitLog)
        .where(
            HabitLog.user_id == user.id,
            col(HabitLog.evidencia_hash).is_not(None),
            col(HabitLog.estado) != LogStatus.RECHAZADO,
        )
        .order_by(col(HabitLog.registrado_en).desc())
        # 400 evidencias son más de un año de un hábito diario. Comparar contra todo el
        # histórico convertiría cada subida en un recorrido de la tabla.
        .limit(400)
    )
    for candidato in candidatos:
        if candidato.evidencia_hash is None:
            continue
        if distancia_hamming(candidato.evidencia_hash, phash) <= game.PHASH_DUPLICATE_DISTANCE:
            return candidato
    return None


# --- Reportes ---


def reportar(
    session: Session,
    reportante: User,
    log: HabitLog,
    motivo: ReportReason,
    comentario: str | None = None,
) -> EvidenceReport:
    """Reporta la evidencia del compañero.

    Solo se puede reportar lo que se puede ver. En Fase 2 lo único visible de otra persona
    es el día del compañero, así que aceptar cualquier id convertiría el endpoint en un
    modo de averiguar qué registros existen sin haberlos visto. La comprobación de pareja
    es la misma que la de la pantalla, por el mismo motivo.
    """
    from app.services import buddy as buddy_service

    if log.user_id == reportante.id:
        raise ConflictError(
            "No puedes reportar tu propia evidencia. Si quieres retirarla, bórrala.",
            code="reporte_propio",
        )
    autor = session.get(User, log.user_id)
    if autor is None:
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada")
    buddy_service.exigir_companeros(session, reportante, autor)
    existente = session.exec(
        select(EvidenceReport).where(
            EvidenceReport.habit_log_id == log.id,
            EvidenceReport.reportante_id == reportante.id,
        )
    ).first()
    if existente is not None:
        raise ConflictError("Ya has reportado esta evidencia", code="reporte_duplicado")

    reporte = EvidenceReport(
        habit_log_id=log.id,
        reportante_id=reportante.id,
        motivo=motivo,
        comentario=comentario,
    )
    session.add(reporte)

    # La evidencia entra en la cola de revisión, pero sigue contando para el día hasta que
    # un humano decida: un reporte es una sospecha, y en una relación de dos personas el
    # reporte también puede ser un enfado.
    if log.estado is LogStatus.APROBADO:
        log.estado = LogStatus.EN_REVISION
        log.motivo_revision = ModerationFlag.REPORTADA
        session.add(log)

    session.commit()
    session.refresh(reporte)
    logger.info("Evidencia reportada", extra={"log_id": log.id, "motivo": str(motivo)})
    return reporte


# --- Panel de administración ---


def exigir_admin(user: User) -> User:
    if not user.es_admin:
        raise ForbiddenError("No tienes acceso a la moderación", code="no_admin")
    return user


def cola(session: Session, limite: int = 100) -> list[HabitLog]:
    """Evidencia pendiente de revisión, la más antigua primero.

    El orden es deliberado: una cola de moderación que se atiende por lo más reciente deja
    los casos viejos ahí para siempre, y son justo los que llevan más tiempo visibles.

    **Lo que espera al jurado del clan no entra aquí** (Fase 3): son dos colas con dos
    propósitos distintos. Esta protege a la plataforma de contenido que no debería
    existir; la del jurado decide si una evidencia demuestra un hábito. Mezclarlas
    ahogaría la primera —la que tiene consecuencias legales— bajo el volumen de la segunda.
    """
    return list(
        session.exec(
            select(HabitLog)
            .where(
                HabitLog.estado == LogStatus.EN_REVISION,
                HabitLog.motivo_revision != ModerationFlag.JURADO,
            )
            .order_by(col(HabitLog.registrado_en))
            .limit(limite)
        )
    )


def contar_pendientes(session: Session) -> int:
    return int(
        session.exec(
            select(func.count())
            .select_from(HabitLog)
            .where(
                HabitLog.estado == LogStatus.EN_REVISION,
                HabitLog.motivo_revision != ModerationFlag.JURADO,
            )
        ).one()
    )


def get_log(session: Session, log_id: int) -> HabitLog:
    log = session.get(HabitLog, log_id)
    if log is None:
        raise NotFoundError("Esa evidencia no existe", code="evidencia_no_encontrada")
    return log


def aprobar(session: Session, admin: User, log: HabitLog, nota: str | None = None) -> HabitLog:
    log.estado = LogStatus.APROBADO
    log.motivo_revision = ModerationFlag.NINGUNA
    log.moderado_por_id = admin.id
    log.moderado_en = utcnow()
    log.nota_moderacion = nota
    session.add(log)
    _cerrar_reportes(session, log, admin, ReportStatus.RESUELTO_VALIDA)
    session.commit()
    session.refresh(log)
    return log


def rechazar(
    session: Session, admin: User, log: HabitLog, nota: str | None = None, borrar_media: bool = True
) -> HabitLog:
    """Retira una evidencia: revierte su XP, borra el objeto del bucket y avisa al autor.

    El XP se descuenta pero **el nivel no se recalcula hacia abajo**. Bajar de nivel a
    alguien es la clase de castigo que no compensa: el XP revertido ya impide que ese
    fraude cuente hacia el siguiente nivel, y quitar un nivel que la persona vio ganar
    convierte un caso de moderación en una razón para desinstalar.
    """
    autor = session.get(User, log.user_id)
    if log.xp_otorgado and autor is not None:
        autor.xp_total = max(0, autor.xp_total - log.xp_otorgado)
        session.add(autor)

    log.estado = LogStatus.RECHAZADO
    log.moderado_por_id = admin.id
    log.moderado_en = utcnow()
    log.nota_moderacion = nota
    log.xp_otorgado = 0

    if borrar_media and log.evidencia_key:
        try:
            storage.delete_object(log.evidencia_key)
            log.evidencia_purgada_en = utcnow()
        except Exception:  # noqa: BLE001
            # Que el bucket no responda no puede impedir marcar la evidencia como
            # rechazada: dejarla aprobada sería lo peor de los dos mundos.
            logger.error("No se pudo borrar la evidencia rechazada", extra={"log_id": log.id})

    session.add(log)
    _cerrar_reportes(session, log, admin, ReportStatus.RESUELTO_RETIRADA)
    session.commit()
    session.refresh(log)

    if autor is not None:
        notifications.evidencia_rechazada(session, autor, log.id, nota)
    logger.info("Evidencia rechazada", extra={"log_id": log.id, "admin": admin.id})
    return log


def _cerrar_reportes(session: Session, log: HabitLog, admin: User, resultado: ReportStatus) -> None:
    ahora = utcnow()
    abiertos = session.exec(
        select(EvidenceReport).where(
            EvidenceReport.habit_log_id == log.id,
            EvidenceReport.estado == ReportStatus.ABIERTO,
        )
    )
    for reporte in abiertos:
        reporte.estado = resultado
        reporte.resuelto_en = ahora
        reporte.resuelto_por_id = admin.id
        session.add(reporte)


def suspender_usuario(session: Session, admin: User, objetivo: User, motivo: str) -> User:
    """Suspensión por moderación: distinta del bloqueo por HP 0.

    El bloqueo por HP se resuelve solo, cumpliendo un día. Este no: es una decisión humana
    y solo otra decisión humana lo levanta. Se revocan además todas las sesiones, o la
    suspensión no surtiría efecto hasta que caducara el access token.
    """
    if objetivo.id == admin.id:
        raise ConflictError("No puedes suspenderte a ti mismo", code="suspension_propia")
    objetivo.suspendido_en = utcnow()
    objetivo.motivo_suspension = motivo
    session.add(objetivo)
    session.commit()

    from app.services import auth as auth_service

    auth_service.revocar_todas_las_sesiones(session, objetivo.id)
    session.refresh(objetivo)
    logger.warning(
        "Usuario suspendido", extra={"user_id": objetivo.id, "admin": admin.id, "motivo": motivo}
    )
    return objetivo


def levantar_suspension(session: Session, admin: User, objetivo: User) -> User:
    objetivo.suspendido_en = None
    objetivo.motivo_suspension = None
    session.add(objetivo)
    session.commit()
    session.refresh(objetivo)
    logger.info("Suspensión levantada", extra={"user_id": objetivo.id, "admin": admin.id})
    return objetivo
