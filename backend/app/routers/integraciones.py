"""Conexión con servicios de actividad y verificación automática de hábitos (Fase 4).

El vaivén de OAuth pasa por el frontend y no por aquí: Strava devuelve el navegador a una
pantalla de Next, que reenvía el código a `/integraciones/strava/callback` con la sesión
puesta. La API nunca recibe una redirección del navegador, y por eso no hay ningún
endpoint que responda con un `302` a un dominio externo.
"""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep, VerifiedUser
from app.core.errors import BadRequestError, ConflictError
from app.integrations.base import IntegracionError
from app.schemas.habit import HabitOut
from app.schemas.integracion import (
    ActividadOut,
    AutorizacionOut,
    CallbackIn,
    ConexionOut,
    IntegracionesOut,
    SincronizacionOut,
    VerificacionIn,
)
from app.services import habits as habits_service
from app.services import integraciones as integraciones_service

router = APIRouter(prefix="/integraciones", tags=["integraciones"])


@router.get("", response_model=IntegracionesOut)
def estado(session: SessionDep, user: CurrentUser) -> IntegracionesOut:
    """Qué hay conectado y qué se ha traído. Funciona igual sin nada conectado."""
    cuenta = integraciones_service.cuenta_de(session, user)
    return IntegracionesOut(
        disponible=integraciones_service.disponible(),
        conexion=ConexionOut.model_validate(cuenta, from_attributes=True) if cuenta else None,
        actividades=[
            _actividad(a) for a in integraciones_service.actividades_recientes(session, user)
        ],
    )


@router.get("/strava/autorizar", response_model=AutorizacionOut)
def autorizar(user: VerifiedUser) -> AutorizacionOut:
    """La URL a la que mandar el navegador para conceder permiso.

    Exige el correo verificado, a diferencia de casi todo lo demás: conectar una cuenta de
    terceros a una dirección que nadie ha confirmado es la forma de que la conexión acabe
    en la cuenta equivocada.
    """
    return AutorizacionOut(
        url=integraciones_service.url_de_autorizacion(user, integraciones_service.redirect_uri())
    )


@router.post("/strava/callback", response_model=ConexionOut)
def callback(datos: CallbackIn, session: SessionDep, user: CurrentUser) -> ConexionOut:
    """Canjea el código. El `state` tiene que corresponder a quien está en sesión.

    Comprobarlo es lo que impide el CSRF clásico de OAuth: sin esta línea, bastaría con
    que alguien te hiciera abrir un enlace con *su* código para que su Strava quedara
    conectado a tu cuenta y sus carreras marcaran tus hábitos.
    """
    dueno = integraciones_service.usuario_del_state(session, datos.state)
    if dueno.id != user.id:
        raise BadRequestError("Esa autorización no es de esta cuenta", code="state_de_otra_cuenta")
    cuenta = integraciones_service.conectar(
        session, user, datos.code, integraciones_service.redirect_uri()
    )
    return ConexionOut.model_validate(cuenta, from_attributes=True)


@router.delete("/strava", status_code=status.HTTP_204_NO_CONTENT)
def desconectar(session: SessionDep, user: CurrentUser) -> None:
    integraciones_service.desconectar(session, user)


@router.post("/strava/sincronizar", response_model=SincronizacionOut)
def sincronizar(session: SessionDep, user: CurrentUser) -> SincronizacionOut:
    """Trae lo nuevo ahora mismo, sin esperar a la pasada del worker.

    Existe porque la espera de una hora, justo después de terminar de correr, es
    exactamente el momento en que alguien quiere ver que su hábito ya cuenta.
    """
    try:
        registros = integraciones_service.sincronizar(session, user)
    except IntegracionError as exc:
        raise ConflictError(
            "Strava no ha respondido. Vuelve a intentarlo en un rato.", code="sync_fallida"
        ) from exc
    return SincronizacionOut(
        actividades=len(integraciones_service.actividades_recientes(session, user)),
        registros_creados=len(registros),
    )


# --- Verificación por hábito ---


@router.put("/habits/{habit_id}", response_model=HabitOut)
def configurar(
    habit_id: int, datos: VerificacionIn, session: SessionDep, user: CurrentUser
) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    actualizado = integraciones_service.configurar_verificacion(
        session,
        user,
        habit,
        deporte=datos.deporte,
        metrica=datos.metrica,
        minimo=datos.minimo,
    )
    return HabitOut.desde_modelo(actualizado, habits_service.cooldown_hasta(actualizado))


@router.delete("/habits/{habit_id}", response_model=HabitOut)
def quitar(habit_id: int, session: SessionDep, user: CurrentUser) -> HabitOut:
    habit = habits_service.get_del_usuario(session, user, habit_id)
    actualizado = integraciones_service.quitar_verificacion(session, habit)
    return HabitOut.desde_modelo(actualizado, habits_service.cooldown_hasta(actualizado))


def _actividad(actividad) -> ActividadOut:  # noqa: ANN001
    return ActividadOut(
        id=actividad.id,
        proveedor=actividad.proveedor,
        nombre=actividad.nombre,
        deporte=actividad.deporte,
        comienzo=actividad.comienzo,
        fecha_local=actividad.fecha_local,
        duracion_minutos=actividad.duracion_minutos,
        distancia_km=actividad.distancia_km,
        habit_log_id=actividad.habit_log_id,
    )
