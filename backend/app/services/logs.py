"""Completar un hábito: evidencia, XP y el día en curso.

Este es el bucle central del producto. Todo lo demás —el catálogo, el perfil, la boleta—
existe para que esta función se ejecute una vez al día.

Reglas que se aplican aquí y en ningún otro sitio:

1. **Un hábito solo se puede registrar el día en que cuenta.** Ni ayer ni mañana: la
   fecha la pone el servidor a partir de la zona horaria del usuario, nunca el cliente.
   Dejar que el cliente mande la fecha sería dejar que rellenase la semana entera el
   domingo por la noche.
2. **La evidencia tiene que ser del tipo que el hábito pide.** Un hábito de foto no se
   cierra con una línea de texto; si se pudiera, la mitad del producto —"evidencia sobre
   intención"— sería opcional.
3. **Sin consentimiento explícito no se sube multimedia.** La evidencia de ejercicio,
   sueño o alimentación puede ser dato de salud (art. 9 RGPD) y el consentimiento es
   separado y revocable (DECISIONS.md §6.1). Revocarlo no borra lo ya subido, pero impide
   subir más.
4. **El XP se otorga al registrar, no al cerrar el día.** El usuario ve la recompensa en
   el momento en que hace el esfuerzo. El bonus de día perfecto y las monedas sí esperan
   al cierre, porque hasta entonces no se sabe si el día fue perfecto.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.analytics.client import capture
from app.analytics.events import Event
from app.core import game, scoring
from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.media import MediaInvalidaError, duracion_mp4, normalizar_foto, phash
from app.core.time import local_today
from app.models.enums import EvidenceType, LogStatus, ModerationFlag
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.user import User
from app.services import moderation, notifications
from app.storage import client as storage

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Archivo:
    """Un fichero recién subido, ya leído. Lo construye el router desde el `UploadFile`."""

    contenido: bytes
    content_type: str
    filename: str


# --- El día en curso ---


def habitos_del_dia(session: Session, user: User, dia: date | None = None) -> list[Habit]:
    """Hábitos que cuentan un día local concreto, en el orden en que se muestran.

    Se filtra en Python y no en SQL a propósito: la pertenencia a la lista activa depende
    de `activo_desde`, `inactivo_desde` y la máscara de días de la semana, y esa regla ya
    vive en `Habit.cuenta_el_dia()`. Escribirla otra vez como `WHERE` sería tener dos
    definiciones de "cuenta hoy" que pueden divergir. Son como mucho cinco filas.
    """
    dia = dia or local_today(user.timezone)
    habitos = session.exec(
        select(Habit).where(Habit.user_id == user.id, col(Habit.archivado_en).is_(None))
    )
    return sorted(
        (h for h in habitos if h.cuenta_el_dia(dia)),
        key=lambda h: (h.creado_en, h.id or 0),
    )


def logs_del_dia(session: Session, user: User, dia: date | None = None) -> dict[int, HabitLog]:
    """Logs de un día, indexados por `habit_id`. Incluye los rechazados: la interfaz tiene
    que poder decir "esta se retiró" en lugar de presentar el hábito como si nadie lo
    hubiera intentado."""
    dia = dia or local_today(user.timezone)
    filas = session.exec(
        select(HabitLog).where(HabitLog.user_id == user.id, HabitLog.fecha_local == dia)
    )
    return {fila.habit_id: fila for fila in filas}


def get_log(session: Session, user: User, log_id: int) -> HabitLog:
    log = session.get(HabitLog, log_id)
    if log is None or log.user_id != user.id:
        raise NotFoundError("Ese registro no existe", code="log_no_encontrado")
    return log


def evidencia_url(log: HabitLog) -> str | None:
    """URL firmada de vida corta. `None` si no hay media o si ya se purgó (ADR-003)."""
    if not log.tiene_media:
        return None
    try:
        return storage.signed_url(log.evidencia_key)
    except Exception:  # noqa: BLE001
        logger.warning("No se pudo firmar la URL de la evidencia", extra={"log_id": log.id})
        return None


# --- Registrar ---


def registrar(
    session: Session,
    user: User,
    habit: Habit,
    *,
    archivo: Archivo | None = None,
    texto: str | None = None,
    valor_metrica: Decimal | None = None,
    nota: str | None = None,
) -> HabitLog:
    """Registra el hábito de hoy con su evidencia y otorga el XP correspondiente."""
    hoy = local_today(user.timezone)
    _exigir_registrable(session, user, habit, hoy)

    tipo = habit.tipo_evidencia
    clave: str | None = None
    huella: str | None = None
    motivo = ModerationFlag.NINGUNA

    if tipo is EvidenceType.TEXTO:
        limpio = (texto or "").strip()
        if len(limpio) < 10:
            raise BadRequestError(
                "Cuenta qué has hecho con un poco más de detalle: al menos 10 caracteres.",
                code="texto_insuficiente",
            )
        texto = limpio
    elif tipo is EvidenceType.CHECKBOX:
        texto = None
    else:
        if archivo is None:
            pieza = "una foto" if tipo is EvidenceType.FOTO else "un vídeo"
            raise BadRequestError(f"Este hábito se demuestra con {pieza}.", code="falta_evidencia")
        _exigir_consentimiento(user)
        contenido, content_type, huella = _preparar_media(tipo, archivo)
        motivo = _clasificar(session, user, contenido, content_type, huella)
        # La clave se construye antes de tener el id del log: el prefijo es por usuario,
        # que es lo que el borrado de cuenta necesita, y el nombre lleva un UUID que ya
        # garantiza unicidad. Esperar al id obligaría a insertar, subir y actualizar.
        clave = storage.build_evidence_key(user.id, hoy.isoformat(), archivo.filename)
        try:
            storage.upload_bytes(clave, contenido, content_type)
        except Exception as exc:  # noqa: BLE001
            logger.error("Fallo al subir la evidencia", extra={"user_id": user.id}, exc_info=True)
            raise BadRequestError(
                "No hemos podido guardar tu evidencia. Inténtalo otra vez en un momento.",
                code="subida_fallida",
            ) from exc

    # El jurado del clan (Fase 3) se aplica solo si no hay ya un motivo de revisión: una
    # foto que el detector marcó como reutilizada tiene que ir a moderación de verdad, no
    # al voto de cinco compañeros que no pueden ver el histórico de nadie.
    # Un hábito sin evidencia no pasa por el jurado: no hay nada que mirar, y pedirle a
    # cinco personas que voten sobre una casilla marcada gasta la única atención que el
    # jurado tiene (ADR-028).
    if (
        motivo is ModerationFlag.NINGUNA
        and tipo is not EvidenceType.CHECKBOX
        and _hay_jurado(session, user)
    ):
        motivo = ModerationFlag.JURADO

    log = HabitLog(
        habit_id=habit.id,
        user_id=user.id,
        fecha_local=hoy,
        tipo_evidencia=tipo,
        evidencia_key=clave,
        evidencia_texto=texto,
        evidencia_hash=huella,
        valor_metrica=valor_metrica,
        nota=(nota or "").strip() or None,
        estado=(
            LogStatus.EN_REVISION if motivo is not ModerationFlag.NINGUNA else LogStatus.APROBADO
        ),
        motivo_revision=motivo,
        xp_otorgado=scoring.xp_por_habito(
            habit.dificultad,
            user.racha_actual,
            sin_evidencia=tipo is EvidenceType.CHECKBOX,
        ),
    )

    try:
        session.add(log)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        # El índice único `(habit_id, fecha_local)` es lo que separa dos peticiones
        # simultáneas. Si aquí falló, el objeto que se acaba de subir no lo referencia
        # nadie: hay que borrarlo o queda huérfano en el bucket para siempre.
        if clave:
            _borrar_silencioso(clave)
        raise ConflictError("Ya has registrado este hábito hoy", code="ya_registrado") from exc

    session.refresh(log)
    otorgar_xp(session, user, log.xp_otorgado)

    capture(
        Event.EVIDENCE_SUBMITTED,
        str(user.id),
        {
            "tipo": str(tipo),
            "dificultad": str(habit.dificultad),
            "xp": log.xp_otorgado,
            "en_revision": motivo is not ModerationFlag.NINGUNA,
        },
    )
    _avisar_al_companero_si_dia_completo(session, user, hoy)
    if log.motivo_revision is ModerationFlag.JURADO:
        _avisar_al_jurado(session, user, log)
    _repartir_insignias(session, user)
    return log


def borrar(session: Session, user: User, log: HabitLog) -> None:
    """Deshacer un registro. Solo el del día en curso, y solo si no está en revisión.

    Se permite deshacer porque equivocarse de hábito al subir una foto es trivial y
    quedarse con el error un día entero, desproporcionado. Se limita al día en curso
    porque borrar un día ya cerrado significaría reescribir HP y racha hacia atrás.

    Un registro en revisión no se puede borrar: si se pudiera, la respuesta a que te
    marquen una evidencia sería borrarla y volver a subirla.
    """
    hoy = local_today(user.timezone)
    if log.fecha_local != hoy:
        raise ConflictError(
            "Solo puedes deshacer el registro de hoy: los días anteriores ya están cerrados.",
            code="dia_cerrado",
        )
    _exigir_dia_abierto(user, hoy)
    if log.estado is not LogStatus.APROBADO:
        raise ConflictError(
            "Esta evidencia está en revisión y no se puede borrar", code="log_en_revision"
        )

    if log.xp_otorgado:
        user.xp_total = max(0, user.xp_total - log.xp_otorgado)
        user.nivel = scoring.nivel_para_xp(user.xp_total)
        session.add(user)
    if log.evidencia_key:
        _borrar_silencioso(log.evidencia_key)
    session.delete(log)
    session.commit()


# --- Comprobaciones ---


def _exigir_dia_abierto(user: User, hoy: date) -> None:
    """El día que el cierre ya ha contado no se toca, aunque el reloj diga que es hoy.

    Pasa al cambiar la zona horaria hacia el oeste: cerrado el día en Madrid a las 04:00,
    en Los Ángeles aún es la tarde de ese mismo día. Registrar entonces daría XP por un
    día que ya restó vida por fallado, y deshacer quitaría un registro que ya sumó.
    """
    if user.fecha_ultimo_cierre is not None and hoy <= user.fecha_ultimo_cierre:
        raise ConflictError(
            "Ese día ya se ha cerrado y no se puede cambiar. Lo que cuenta ahora es el siguiente.",
            code="dia_cerrado",
        )


def _exigir_registrable(session: Session, user: User, habit: Habit, hoy: date) -> None:
    if settings.REQUIRE_VERIFIED_EMAIL and not user.email_verificado:
        raise ForbiddenError(
            "Confirma tu correo antes de registrar hábitos", code="email_no_verificado"
        )
    if habit.archivado:
        raise ConflictError("Ese hábito está archivado", code="habito_archivado")
    _exigir_dia_abierto(user, hoy)
    if not habit.cuenta_el_dia(hoy):
        # Un mensaje distinto según el motivo: "aún no cuenta" es una espera de un día y
        # "hoy no toca" es la configuración del usuario. Confundirlos parece un fallo.
        if habit.activo and habit.activo_desde and hoy < habit.activo_desde:
            raise ConflictError(
                f"Este hábito empieza a contar el {habit.activo_desde.isoformat()}: "
                "los cambios entran en vigor al día siguiente.",
                code="habito_aun_no_activo",
            )
        raise ConflictError(
            "Este hábito no está programado para hoy", code="habito_no_programado_hoy"
        )


def _exigir_consentimiento(user: User) -> None:
    if user.consent_evidencia_en is None:
        raise ForbiddenError(
            "Para subir fotos o vídeos necesitamos tu consentimiento explícito. "
            "Puedes darlo —y retirarlo— desde tu perfil.",
            code="sin_consentimiento_evidencia",
        )


def _preparar_media(tipo: EvidenceType, archivo: Archivo) -> tuple[bytes, str, str | None]:
    """Valida, normaliza y calcula la huella. Devuelve `(contenido, content_type, pHash)`."""
    try:
        kind = storage.validate_media(archivo.content_type, len(archivo.contenido))
    except ValueError as exc:
        raise BadRequestError(str(exc), code="media_invalida") from exc

    esperado = "photo" if tipo is EvidenceType.FOTO else "video"
    if kind != esperado:
        raise BadRequestError(
            f"Este hábito pide {'una foto' if esperado == 'photo' else 'un vídeo'}.",
            code="tipo_evidencia_incorrecto",
        )

    if kind == "photo":
        huella = phash(archivo.contenido)
        try:
            contenido, content_type = normalizar_foto(archivo.contenido)
        except MediaInvalidaError as exc:
            raise BadRequestError(str(exc), code="media_invalida") from exc
        return contenido, content_type, huella

    duracion = duracion_mp4(io.BytesIO(archivo.contenido))
    if duracion is not None and duracion > settings.MAX_VIDEO_SECONDS:
        raise BadRequestError(
            f"El vídeo dura {duracion:.0f} s y el máximo son {settings.MAX_VIDEO_SECONDS}.",
            code="video_demasiado_largo",
        )
    # Los vídeos no llevan huella perceptual: calcularla exige decodificar fotogramas, y
    # eso es trabajo de la cola de Fase 3, no del camino de una petición.
    return archivo.contenido, archivo.content_type, None


def _clasificar(
    session: Session, user: User, contenido: bytes, content_type: str, huella: str | None
) -> ModerationFlag:
    if moderation.clasificar_contenido(contenido, content_type) is ModerationFlag.CONTENIDO:
        return ModerationFlag.CONTENIDO
    if moderation.buscar_reutilizada(session, user, huella) is not None:
        logger.info("Evidencia con huella repetida", extra={"user_id": user.id})
        return ModerationFlag.DUPLICADA
    return ModerationFlag.NINGUNA


# --- Efectos ---


def otorgar_xp(session: Session, user: User, xp: int) -> None:
    """Suma XP, sube de nivel y reparte monedas. Público desde la Fase 4: el registro
    automático de las integraciones tiene el mismo efecto que el manual, y dos funciones
    que suben de nivel serían dos sitios donde el nivel puede quedarse a medias."""
    if xp <= 0:
        return
    nivel_previo = user.nivel
    user.xp_total += xp
    user.nivel = scoring.nivel_para_xp(user.xp_total)
    if user.nivel > nivel_previo:
        user.coins += game.COINS_LEVEL_UP * (user.nivel - nivel_previo)
    session.add(user)
    session.commit()
    session.refresh(user)
    if user.nivel > nivel_previo:
        notifications.nivel_subido(session, user, user.nivel, scoring.liga_de_nivel(user.nivel))


def _repartir_insignias(session: Session, user: User) -> None:
    """Reparte las insignias que toquen. Import diferido para no cerrar el círculo
    `logros -> retos -> logs`, y silencioso porque una insignia no puede tumbar el
    registro de una evidencia."""
    from app.services import logros as logros_service

    logros_service.evaluar_silencioso(session, user)


def _hay_jurado(session: Session, user: User) -> bool:
    """Si el clan de esta persona valida por pares. Import diferido: `jurado` importa
    `clanes`, que a su vez importa este módulo para componer el día del grupo."""
    from app.services import jurado as jurado_service

    return jurado_service.jurado_activo_para(session, user) is not None


def _avisar_al_jurado(session: Session, user: User, log: HabitLog) -> None:
    """Avisa a los compañeros de clan de que hay evidencia esperando su voto.

    Uno por evidencia y no un resumen diario: la evidencia caduca a las 48 horas y un
    resumen que llegue después no sirve para votar. La deduplicación de `notifications`
    impide que un reintento lo mande dos veces.
    """
    from app.services import clanes as clanes_service

    clan = clanes_service.clan_de(session, user)
    if clan is None:
        return
    for companero in clanes_service.usuarios_del_clan(session, clan):
        if companero.id != user.id:
            notifications.jurado_pendiente(session, companero, user, log.id)


def _avisar_al_companero_si_dia_completo(session: Session, user: User, hoy: date) -> None:
    """Si con este registro el día queda completo, se lo dice al compañero.

    Es la única notificación del MVP que sale de una acción y no del cierre de día, y la
    que hace que la pareja funcione: enterarse a las 21:00 de que el otro ya ha terminado
    es lo que empuja a terminar también.
    """
    from app.services import buddy as buddy_service

    programados = habitos_del_dia(session, user, hoy)
    if not programados:
        return
    logs = logs_del_dia(session, user, hoy)
    cumplidos = sum(1 for h in programados if (log := logs.get(h.id)) and log.cuenta_como_cumplido)
    if cumplidos < len(programados):
        return
    companero = buddy_service.companero_actual(session, user)
    if companero is not None:
        notifications.buddy_dia_completo(session, companero, user, hoy)


def _borrar_silencioso(clave: str) -> None:
    try:
        storage.delete_object(clave)
    except Exception:  # noqa: BLE001
        logger.warning("Objeto huérfano en el bucket", extra={"key": clave})
