"""Creación y lectura de avisos in-app.

Todas las notificaciones del sistema se escriben desde aquí, con el texto ya redactado.
La razón está en el modelo: una notificación es un hecho fechado y tiene que seguir
diciendo lo que dijo aunque el copy cambie.

**Crear una notificación no puede tumbar la operación que la provoca.** El cierre de día
que falla al insertar un aviso habría aplicado ya el daño de HP; reintentar ese cierre
duplicaría el daño si la idempotencia no lo parase, y confiar en que lo pare no es motivo
para provocarlo. Por eso `_crear` traga sus propios errores igual que hace `capture()` con
la analítica.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.core import game
from app.db.types import utcnow
from app.models.challenge import Challenge
from app.models.clan import Clan
from app.models.enums import Division, MovimientoDivision, NotificationType
from app.models.notification import Notification
from app.models.user import User

logger = logging.getLogger(__name__)

_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def _dia(fecha: date) -> str:
    """«jueves 10 de septiembre».

    Un aviso de cierre puede llegar días después del día del que habla —el worker
    recupera atrasos— y todos llevan la hora en que se crearon, no la del día cerrado.
    Sin la fecha en el texto, quien vuelve tras una semana ve siete avisos iguales.
    """
    return f"{_DIAS[fecha.weekday()]} {fecha.day} de {_MESES[fecha.month - 1]}"


def _puntos(valor: Decimal | int) -> str:
    """«20» y no «20.00»; «2,5» con la coma de aquí."""
    cifra = Decimal(valor)
    entera = cifra.quantize(Decimal(1))
    texto = str(entera) if entera == cifra else str(cifra.normalize())
    return texto.replace(".", ",")


def _crear(
    session: Session,
    user_id: int,
    tipo: NotificationType,
    titulo: str,
    cuerpo: str,
    payload: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
) -> Notification | None:
    """Inserta un aviso. `None` si ya existía uno con la misma clave, o si falló.

    La deduplicación se apoya en el índice único y no en un `SELECT` previo: el worker
    puede recuperar un backlog desde dos procesos y solo la restricción los separa.
    """
    aviso = Notification(
        user_id=user_id,
        tipo=tipo,
        titulo=titulo,
        cuerpo=cuerpo,
        payload=payload,
        dedupe_key=dedupe_key,
    )
    try:
        session.add(aviso)
        session.commit()
        session.refresh(aviso)
    except IntegrityError:
        session.rollback()
        return None
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.warning("No se pudo crear la notificación", extra={"tipo": str(tipo)}, exc_info=True)
        return None

    # El push cuelga de aquí y no de cada emisor: así ningún aviso nuevo se queda sin
    # empujar por olvido, y la decisión de cuáles merecen interrumpir vive en un solo
    # sitio (`push.EMPUJABLES`). Como `_crear`, no puede tumbar lo que lo provocó.
    _empujar(session, user_id, tipo, titulo, cuerpo, payload)
    return aviso


def _empujar(
    session: Session,
    user_id: int,
    tipo: NotificationType,
    titulo: str,
    cuerpo: str,
    payload: dict[str, Any] | None,
) -> None:
    from app.services import push as push_service

    if tipo not in push_service.EMPUJABLES or not push_service.activo():
        return
    try:
        destinatario = session.get(User, user_id)
        if destinatario is not None:
            push_service.enviar(session, destinatario, tipo, titulo, cuerpo, payload)
    except Exception:  # noqa: BLE001
        logger.exception("Fallo al empujar la notificación", extra={"user_id": user_id})


# --- Consultas ---


def listar(session: Session, user: User, solo_no_leidas: bool = False, limite: int = 50):
    consulta = select(Notification).where(Notification.user_id == user.id)
    if solo_no_leidas:
        consulta = consulta.where(col(Notification.leida_en).is_(None))
    return list(session.exec(consulta.order_by(col(Notification.creada_en).desc()).limit(limite)))


def contar_no_leidas(session: Session, user: User) -> int:
    return int(
        session.exec(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, col(Notification.leida_en).is_(None))
        ).one()
    )


def marcar_leidas(session: Session, user: User, ids: list[int] | None = None) -> int:
    consulta = select(Notification).where(
        Notification.user_id == user.id, col(Notification.leida_en).is_(None)
    )
    if ids is not None:
        consulta = consulta.where(col(Notification.id).in_(ids))
    ahora = utcnow()
    avisos = list(session.exec(consulta))
    for aviso in avisos:
        aviso.leida_en = ahora
        session.add(aviso)
    session.commit()
    return len(avisos)


# --- Emisores ---
#
# Uno por situación, en lugar de que cada servicio componga su texto. Así el catálogo de
# lo que Kaizu le dice al usuario cabe en una pantalla y se puede revisar de una sentada.


def habito_pendiente(session: Session, user: User, dia: date, pendientes: int) -> None:
    plural = "hábito" if pendientes == 1 else "hábitos"
    _crear(
        session,
        user.id,
        NotificationType.HABITO_PENDIENTE,
        f"Te {'queda' if pendientes == 1 else 'quedan'} {pendientes} {plural} hoy",
        "Aún estás a tiempo. Recuerda que basta con cumplir dos de cada tres para no perder vida.",
        {"fecha": dia.isoformat(), "pendientes": pendientes},
        dedupe_key=f"pendiente:{dia.isoformat()}",
    )


def dia_cerrado(
    session: Session, user: User, dia: date, cumplidos: int, programados: int, delta_hp
) -> None:
    if delta_hp > 0:
        efecto = f"Recuperas {_puntos(delta_hp)} puntos de vida."
    elif delta_hp < 0:
        efecto = f"Pierdes {_puntos(-delta_hp)} puntos de vida."
    else:
        efecto = "Tu vida no cambia."
    _crear(
        session,
        user.id,
        NotificationType.DIA_CERRADO,
        f"Día cerrado: {cumplidos} de {programados}",
        f"El {_dia(dia)}. {efecto}",
        {"fecha": dia.isoformat(), "cumplidos": cumplidos, "programados": programados},
        dedupe_key=f"cierre:{dia.isoformat()}",
    )


def nivel_subido(session: Session, user: User, nivel: int, liga: str) -> None:
    _crear(
        session,
        user.id,
        NotificationType.NIVEL_SUBIDO,
        f"Nivel {nivel}",
        f"Sigues en {liga}. Cada nivel cuesta un poco más que el anterior.",
        {"nivel": nivel, "liga": liga},
        dedupe_key=f"nivel:{nivel}",
    )


def hp_bajo(session: Session, user: User, hp, dia: date) -> None:
    _crear(
        session,
        user.id,
        NotificationType.HP_BAJO,
        f"Te quedan {_puntos(hp)} puntos de vida",
        f"Un día completo te devuelve {_puntos(game.HEAL_FULL_SUCCESS_DAY)}. "
        "Si llegas a 0, la cuenta se bloquea.",
        {"hp": str(hp)},
        dedupe_key=f"hp_bajo:{dia.isoformat()}",
    )


def cuenta_bloqueada(session: Session, user: User, dia: date) -> None:
    _crear(
        session,
        user.id,
        NotificationType.CUENTA_BLOQUEADA,
        "Tu cuenta se ha bloqueado",
        "Has llegado a 0 de vida. Completa un día entero y recuperas "
        f"{game.HP_ON_UNBLOCK} puntos y el acceso.",
        {"fecha": dia.isoformat()},
        dedupe_key=f"bloqueo:{dia.isoformat()}",
    )


def cuenta_desbloqueada(session: Session, user: User, dia: date) -> None:
    _crear(
        session,
        user.id,
        NotificationType.CUENTA_DESBLOQUEADA,
        "Cuenta recuperada",
        f"Día completo. Vuelves con {game.HP_ON_UNBLOCK} puntos de vida: ve despacio.",
        {"fecha": dia.isoformat()},
        dedupe_key=f"desbloqueo:{dia.isoformat()}",
    )


def racha_rota(session: Session, user: User, racha: int, dia: date) -> None:
    _crear(
        session,
        user.id,
        NotificationType.RACHA_ROTA,
        f"Se ha roto tu racha de {racha} días",
        "Empieza otra hoy. La marca que tienes que batir sigue guardada en tu perfil.",
        {"racha": racha, "fecha": dia.isoformat()},
        dedupe_key=f"racha_rota:{dia.isoformat()}",
    )


def escudo_usado(session: Session, user: User, restantes: int, dia: date) -> None:
    quedan = "queda" if restantes == 1 else "quedan"
    _crear(
        session,
        user.id,
        NotificationType.ESCUDO_USADO,
        "Tu escudo ha salvado la racha",
        f"Ayer no llegaste, pero el escudo lo absorbió. Te {quedan} {restantes}.",
        {"restantes": restantes, "fecha": dia.isoformat()},
        dedupe_key=f"escudo:{dia.isoformat()}",
    )


def evidencia_rechazada(session: Session, user: User, log_id: int, nota: str | None) -> None:
    _crear(
        session,
        user.id,
        NotificationType.EVIDENCIA_RECHAZADA,
        "Una evidencia tuya se ha retirado",
        nota or "No cumplía las normas de la comunidad. El XP correspondiente se ha revertido.",
        {"habit_log_id": log_id},
        dedupe_key=f"rechazo:{log_id}",
    )


def buddy_invitacion(session: Session, invitado: User, solicitante: User) -> None:
    _crear(
        session,
        invitado.id,
        NotificationType.BUDDY_INVITACION,
        f"{solicitante.display_name or solicitante.username} quiere ser tu compañero",
        "Veréis el día del otro y podréis animaros. Puedes aceptar o dejarlo pasar.",
        {"solicitante": solicitante.username},
    )


def buddy_aceptado(session: Session, solicitante: User, invitado: User) -> None:
    _crear(
        session,
        solicitante.id,
        NotificationType.BUDDY_ACEPTADO,
        f"{invitado.display_name or invitado.username} es tu compañero",
        "Ya podéis ver el día del otro desde la pantalla de compañero.",
        {"companero": invitado.username},
    )


def buddy_dia_completo(session: Session, destinatario: User, companero: User, dia: date) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.BUDDY_DIA_COMPLETO,
        f"{companero.display_name or companero.username} ha completado su día",
        "Pásate a verlo y déjale un aplauso.",
        {"companero": companero.username, "fecha": dia.isoformat()},
        dedupe_key=f"buddy_dia:{companero.id}:{dia.isoformat()}",
    )


def buddy_reaccion(session: Session, destinatario: User, autor: User, log_id: int) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.BUDDY_REACCION,
        f"{autor.display_name or autor.username} te ha aplaudido",
        "Alguien ha visto lo que hiciste hoy.",
        {"autor": autor.username, "habit_log_id": log_id},
        dedupe_key=f"reaccion:{log_id}:{autor.id}",
    )


# --- Clan (Fase 3) ---
# El clan no notifica cada evidencia de cada miembro: con seis personas y cinco hábitos,
# eso son treinta avisos diarios y la campana deja de significar nada. Solo se avisa de
# lo que cambia la composición del grupo, que es lo que nadie puede deducir mirando.


def clan_miembro_nuevo(session: Session, destinatario: User, nuevo: User, clan: Clan) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.CLAN_MIEMBRO_NUEVO,
        f"{nuevo.display_name or nuevo.username} se ha unido a {clan.nombre}",
        "Ya podéis ver vuestros días y aplaudiros.",
        {"miembro": nuevo.username, "clan_id": clan.id},
        dedupe_key=f"clan_alta:{clan.id}:{nuevo.id}",
    )


def clan_miembro_salio(session: Session, destinatario: User, saliente: User, clan: Clan) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.CLAN_MIEMBRO_SALIO,
        f"{saliente.display_name or saliente.username} ha dejado {clan.nombre}",
        "El clan sigue en marcha con el resto.",
        {"miembro": saliente.username, "clan_id": clan.id},
    )


def clan_expulsado(session: Session, destinatario: User, clan: Clan) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.CLAN_EXPULSADO,
        f"Ya no formas parte de {clan.nombre}",
        "Puedes entrar en otro clan o fundar el tuyo cuando quieras.",
        {"clan_id": clan.id},
    )


def clan_disuelto(session: Session, destinatario: User, clan: Clan) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.CLAN_DISUELTO,
        f"{clan.nombre} se ha disuelto",
        "Puedes entrar en otro clan o fundar el tuyo cuando quieras.",
        {"clan_id": clan.id},
    )


def clan_liderazgo(session: Session, destinatario: User, clan: Clan) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.CLAN_LIDERAZGO,
        f"Ahora lideras {clan.nombre}",
        "Quien lo lideraba se ha ido. Puedes invitar, expulsar y disolver el clan.",
        {"clan_id": clan.id},
    )


# --- Jurado (Fase 3) ---


def jurado_pendiente(session: Session, destinatario: User, autor: User, log_id: int) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.JURADO_PENDIENTE,
        f"{autor.display_name or autor.username} espera tu voto",
        "Ha subido una evidencia y tu clan decide si vale. Caduca en 48 horas.",
        {"autor": autor.username, "habit_log_id": log_id},
        dedupe_key=f"jurado:{log_id}:{destinatario.id}",
    )


def jurado_validada(session: Session, destinatario: User, log_id: int) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.JURADO_VALIDADA,
        "Tu clan ha dado por buena tu evidencia",
        "Dos personas la han validado.",
        {"habit_log_id": log_id},
        dedupe_key=f"jurado_ok:{log_id}",
    )


# --- Temporada (Fase 3) ---

_TEXTO_MOVIMIENTO = {
    MovimientoDivision.SUBE: ("Subes de división", "Has ascendido a {destino}."),
    MovimientoDivision.BAJA: ("Bajas de división", "La semana que viene compites en {destino}."),
    MovimientoDivision.SIGUE: ("Sigues en {division}", "Otra semana en la misma división."),
}


def temporada_cerrada(
    session: Session,
    destinatario: User,
    numero: int,
    division: Division,
    movimiento: MovimientoDivision,
    posicion: int,
) -> None:
    """El resultado de la semana. Uno por persona y temporada, deduplicado por si el
    worker reintenta el cierre."""
    from app.services.ligas import mover

    destino = mover(division, movimiento)
    titulo, cuerpo = _TEXTO_MOVIMIENTO[movimiento]
    _crear(
        session,
        destinatario.id,
        NotificationType.TEMPORADA_CERRADA,
        titulo.format(division=str(division).capitalize()),
        f"Temporada {numero}: acabaste en el puesto {posicion}. "
        + cuerpo.format(destino=str(destino).capitalize()),
        {"temporada": numero, "posicion": posicion, "movimiento": str(movimiento)},
        dedupe_key=f"temporada:{numero}:{destinatario.id}",
    )


# --- Retos (Fase 3) ---


def reto_aceptado(session: Session, destinatario: User, rival: User, reto: Challenge) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.RETO_ACEPTADO,
        f"{rival.display_name or rival.username} acepta tu reto",
        f"«{reto.titulo}», {reto.dias} días. Empieza hoy.",
        {"reto_id": reto.id, "rival": rival.username},
        dedupe_key=f"reto_ok:{reto.id}",
    )


def reto_terminado(
    session: Session,
    destinatario: User,
    reto: Challenge,
    *,
    gano: bool,
    empate: bool = False,
) -> None:
    """El resultado. El empate se cuenta como lo que es —los dos cumplieron— y no como una
    derrota compartida."""
    if empate:
        titulo, cuerpo = "Empate", "Los dos habéis aguantado. Cuenta como ganar."
    elif gano:
        titulo, cuerpo = "Has ganado el reto", "Más días cumplidos que tu rival."
    else:
        titulo, cuerpo = "Se acabó el reto", "Esta vez no ha salido. Los días hechos siguen ahí."

    _crear(
        session,
        destinatario.id,
        NotificationType.RETO_TERMINADO,
        titulo,
        f"«{reto.titulo}» · {cuerpo}",
        {"reto_id": reto.id, "gano": gano, "empate": empate},
        dedupe_key=f"reto_fin:{reto.id}:{destinatario.id}",
    )


# --- Logros (Fase 3) ---


def logro_desbloqueado(
    session: Session, destinatario: User, nombre: str, descripcion: str, slug: str
) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.LOGRO_DESBLOQUEADO,
        f"Insignia: {nombre}",
        descripcion,
        {"logro": slug},
        dedupe_key=f"logro:{slug}:{destinatario.id}",
    )


# --- Fase 4 ---


def ajuste_sugerido(
    session: Session, destinatario: User, habito: str, titulo: str, cuerpo: str
) -> None:
    """El sistema propone mover el listón de un hábito.

    Sin `dedupe_key` con fecha: la propuesta ya está limitada por el cooldown de tres
    semanas y por la regla de una pendiente por hábito, así que dos avisos iguales
    significarían dos propuestas distintas separadas por veintiún días, y las dos merecen
    contarse.
    """
    _crear(
        session,
        destinatario.id,
        NotificationType.AJUSTE_SUGERIDO,
        titulo,
        cuerpo,
        {"habito": habito},
    )


def habito_verificado(session: Session, destinatario: User, habito: str, detalle: str) -> None:
    """El sistema ha registrado un hábito con una actividad importada.

    Siempre se avisa, y no es opcional: el sistema puede marcar un hábito por ti, pero no
    en silencio. Quien abra la aplicación y encuentre el día hecho sin saber por qué deja
    de entender su propio marcador.
    """
    _crear(
        session,
        destinatario.id,
        NotificationType.HABITO_VERIFICADO,
        f"«{habito}», dado por hecho",
        f"Lo hemos registrado con tu actividad: {detalle}.",
        {"habito": habito},
    )


def integracion_caducada(session: Session, destinatario: User, proveedor: str) -> None:
    """La conexión con un servicio externo dejó de valer.

    Con `dedupe_key` por proveedor y no por día: mientras siga sin reconectarse, cada
    intento de sincronización volvería a detectarlo, y avisar una vez por hora de lo mismo
    es la forma más rápida de que se apaguen los avisos.
    """
    _crear(
        session,
        destinatario.id,
        NotificationType.INTEGRACION_CADUCADA,
        f"{proveedor} se ha desconectado",
        f"Vuelve a conectar {proveedor} para que tus hábitos se sigan verificando solos.",
        {"proveedor": proveedor},
        dedupe_key=f"integracion:{proveedor}:{destinatario.id}",
    )


def propuesta_resuelta(
    session: Session, autor: User, nombre: str, aprobada: bool, motivo: str | None
) -> None:
    """El catálogo ha aceptado —o no— el hábito que alguien propuso.

    El motivo del rechazo viaja en el cuerpo: un "no" sin explicación es la forma más
    rápida de que esa persona no vuelva a proponer nada.
    """
    if aprobada:
        titulo = f"«{nombre}» ya está en el catálogo"
        cuerpo = "Tu propuesta ha entrado. Cualquiera puede añadirla a sus hábitos."
    else:
        titulo = f"«{nombre}» no ha entrado en el catálogo"
        cuerpo = motivo or "Esta vez no ha salido adelante. Puedes proponer otra cuando quieras."

    _crear(
        session,
        autor.id,
        NotificationType.PROPUESTA_RESUELTA,
        titulo,
        cuerpo,
        {"propuesta": nombre, "aprobada": aprobada},
    )


# --- Fase 5: suscripción ---


def premium_activado(session: Session, destinatario: User, hasta: datetime | None) -> None:
    _crear(
        session,
        destinatario.id,
        NotificationType.PREMIUM_ACTIVADO,
        "Ya eres premium",
        (
            "Gracias por sostener esto. Tienes la analítica completa y los temas de color; "
            "el juego sigue siendo el mismo para todo el mundo."
        ),
        {"hasta": hasta.isoformat() if hasta else None},
    )


def premium_terminado(session: Session, destinatario: User) -> None:
    """Se acabó el periodo pagado.

    El texto insiste en lo que **no** pasa, porque es lo que la gente teme al darse de
    baja: no se pierde ningún dato, ni la racha, ni el histórico. Solo deja de verse la
    analítica larga.
    """
    _crear(
        session,
        destinatario.id,
        NotificationType.PREMIUM_TERMINADO,
        "Tu premium ha terminado",
        (
            "No pierdes nada: tus hábitos, tu racha y tu histórico siguen intactos, y "
            "puedes descargarlo todo cuando quieras. Solo vuelves a ver el último mes en "
            "la analítica."
        ),
    )


def pago_fallido(session: Session, destinatario: User, hasta: datetime | None) -> None:
    """El cobro de la renovación no ha salido.

    Con `dedupe_key` por periodo: Stripe reintenta el cobro varios días y avisar en cada
    intento del mismo problema es la forma más rápida de que se ignoren los avisos.
    """
    _crear(
        session,
        destinatario.id,
        NotificationType.PAGO_FALLIDO,
        "No hemos podido cobrar tu suscripción",
        (
            "Revisa tu tarjeta desde la gestión de tu suscripción. Lo intentaremos otra "
            "vez durante unos días y mientras tanto conservas premium."
        ),
        {"hasta": hasta.isoformat() if hasta else None},
        dedupe_key=f"pago_fallido:{destinatario.id}:{hasta.date() if hasta else 'sin_periodo'}",
    )
