"""El día en curso y el registro de evidencia: el bucle central del producto.

**Estos endpoints no exigen cuenta desbloqueada.** Es deliberado y está explicado en
`api/deps.py`: la salida del bloqueo por HP 0 es completar un día, así que impedir
registrar hábitos a quien está bloqueado convertiría el bloqueo en una salida sin puerta.
"""

from decimal import Decimal

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from sqlmodel import col, select

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.core.errors import BadRequestError
from app.core.ratelimit import consumir
from app.models.enums import EvidenceType
from app.models.habit_log import HabitLog
from app.schemas.log import DiaOut, HabitDelDia, HabitLogOut, ResumenHoyOut
from app.schemas.moderation import ReporteCreate, ReporteOut
from app.services import habits as habits_service
from app.services import logs as logs_service
from app.services import moderation as moderation_service
from app.services import stats as stats_service

router = APIRouter(tags=["dia"])

# Tamaño por encima del cual ni siquiera se intenta leer el cuerpo. Es el límite de vídeo,
# el mayor de los dos: el ajuste fino por tipo lo hace `storage.validate_media` una vez se
# sabe qué clase de fichero es.
LIMITE_ABSOLUTO = settings.MAX_VIDEO_BYTES


def _salida(log, he_aplaudido: bool = False) -> HabitLogOut:  # noqa: ANN001
    return HabitLogOut.desde_modelo(log, logs_service.evidencia_url(log), he_aplaudido)


def _habito_del_dia(habit, log) -> HabitDelDia:  # noqa: ANN001
    return HabitDelDia(
        habit_id=habit.id,
        nombre=habit.nombre,
        criterio_exito=habit.criterio_exito,
        tipo_evidencia=habit.tipo_evidencia,
        dificultad=str(habit.dificultad),
        metrica_nombre=habit.metrica_nombre,
        metrica_unidad=habit.metrica_unidad,
        log=_salida(log) if log is not None else None,
    )


@router.get("/dia", response_model=DiaOut)
def dia_en_curso(session: SessionDep, user: CurrentUser) -> DiaOut:
    """Hábitos de hoy con su estado y el resumen del día. La pantalla principal entera."""
    resumen = stats_service.resumen_hoy(session, user)
    habitos = logs_service.habitos_del_dia(session, user)
    logs = logs_service.logs_del_dia(session, user)
    return DiaOut(
        resumen=ResumenHoyOut(
            fecha=resumen.fecha,
            programados=resumen.programados,
            cumplidos=resumen.cumplidos,
            pendientes=resumen.pendientes,
            dia_completo=resumen.dia_completo,
            delta_hp_previsto=resumen.delta_hp_previsto,
            delta_hp_si_completo=resumen.delta_hp_si_completo,
        ),
        habitos=[_habito_del_dia(h, logs.get(h.id)) for h in habitos],
    )


@router.post(
    "/habits/{habit_id}/completar",
    response_model=HabitLogOut,
    status_code=status.HTTP_201_CREATED,
)
async def completar(
    habit_id: int,
    session: SessionDep,
    user: CurrentUser,
    texto: str | None = Form(default=None),
    valor_metrica: Decimal | None = Form(default=None),
    nota: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
) -> HabitLogOut:
    """Registra el hábito de hoy con su evidencia.

    Todo el cuerpo va como `multipart` aunque la evidencia sea de texto: si hubiera dos
    endpoints, uno JSON y otro multipart, el cliente tendría que ramificar por tipo de
    hábito antes de saber si el hábito existe.

    **La fecha no viaja en la petición.** La pone el servidor desde la zona horaria del
    usuario. Aceptarla del cliente sería aceptar que se rellene la semana el domingo.
    """
    habit = habits_service.get_del_usuario(session, user, habit_id)

    archivo = None
    if file is not None and file.filename:
        # Se cuenta por cuenta y no por IP: un piso o una oficina salen por una sola
        # dirección y no tienen por qué compartir cupo. Solo cuando hay archivo, porque
        # es el archivo lo que cuesta bucket, Pillow y, si está encendida, una llamada al
        # modelo de visión; registrar un hábito de texto no gasta nada de eso.
        consumir("subida", f"user:{user.id}")
        contenido = await file.read()
        if len(contenido) > LIMITE_ABSOLUTO:
            raise BadRequestError(
                f"El archivo supera el límite de {LIMITE_ABSOLUTO // (1024 * 1024)} MB",
                code="archivo_demasiado_grande",
            )
        archivo = logs_service.Archivo(
            contenido=contenido,
            content_type=file.content_type or "application/octet-stream",
            filename=file.filename,
        )
    elif habit.tipo_evidencia in (EvidenceType.FOTO, EvidenceType.VIDEO):
        raise BadRequestError("Falta el archivo de evidencia", code="falta_evidencia")

    log = logs_service.registrar(
        session,
        user,
        habit,
        archivo=archivo,
        texto=texto,
        valor_metrica=valor_metrica,
        nota=nota,
    )
    return _salida(log)


@router.delete("/habit-logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def deshacer(log_id: int, session: SessionDep, user: CurrentUser) -> None:
    """Deshace el registro de hoy. Los días anteriores ya están cerrados."""
    log = logs_service.get_log(session, user, log_id)
    logs_service.borrar(session, user, log)


@router.get("/habit-logs", response_model=list[HabitLogOut])
def historial(
    session: SessionDep,
    user: CurrentUser,
    habit_id: int | None = Query(default=None),
    limite: int = Query(default=60, ge=1, le=365),
) -> list[HabitLogOut]:
    consulta = select(HabitLog).where(HabitLog.user_id == user.id)
    if habit_id is not None:
        consulta = consulta.where(HabitLog.habit_id == habit_id)
    filas = session.exec(consulta.order_by(col(HabitLog.fecha_local).desc()).limit(limite))
    return [_salida(fila) for fila in filas]


@router.post(
    "/habit-logs/{log_id}/reportar",
    response_model=ReporteOut,
    status_code=status.HTTP_201_CREATED,
)
def reportar(
    log_id: int, datos: ReporteCreate, session: SessionDep, user: CurrentUser
) -> ReporteOut:
    """Reporta una evidencia del compañero (DECISIONS.md §6.3).

    Solo se puede reportar lo que se puede ver, y en Fase 2 lo único visible de otra
    persona es el día del compañero. Aceptar un id cualquiera convertiría este endpoint en
    una forma de averiguar qué registros existen sin haberlos visto nunca.
    """
    log = moderation_service.get_log(session, log_id)
    reporte = moderation_service.reportar(session, user, log, datos.motivo, datos.comentario)
    return ReporteOut.model_validate(reporte, from_attributes=True)
