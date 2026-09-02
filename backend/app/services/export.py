"""Exportación de datos del usuario (DECISIONS.md §7, principio 5 de PROJECT.md §1).

Cumple dos cosas a la vez, y por eso se adelanta a la Fase 2 en lugar de esperar a la
analítica avanzada de la Fase 4:

- **La promesa del producto**: "todo dato de progreso es exportable y del usuario".
- **El derecho de portabilidad** del art. 20 del RGPD, que exige un formato estructurado,
  de uso común y lectura mecánica.

Se exporta el histórico entero, no la ventana de la boleta: la portabilidad no admite que
el responsable decida qué trozo de tus datos te lleva.

**No se exportan las fotos.** Salen enlazadas por su clave, que sin firmar no abre nada.
Meter cincuenta megas de multimedia en un JSON es un fichero que ningún navegador
descarga y ninguna herramienta lee; quien quiera sus fotos las tiene en la pantalla de
cada día, y el borrado de cuenta sí las elimina de verdad.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any

from sqlmodel import Session, col, select

from app.core import scoring
from app.db.types import utcnow
from app.models.day_close import DayClose
from app.models.habit import Habit
from app.models.habit_log import HabitLog
from app.models.integration import ExternalActivity
from app.models.rest import RestPeriod
from app.models.user import User

VERSION_EXPORT = 1


def _iso(valor: Any) -> Any:
    return valor.isoformat() if isinstance(valor, date | datetime) else valor


def como_json(session: Session, user: User) -> dict[str, Any]:
    """El histórico completo en un diccionario serializable."""
    habitos = list(
        session.exec(select(Habit).where(Habit.user_id == user.id).order_by(col(Habit.creado_en)))
    )
    logs = list(
        session.exec(
            select(HabitLog).where(HabitLog.user_id == user.id).order_by(col(HabitLog.fecha_local))
        )
    )
    cierres = list(
        session.exec(
            select(DayClose).where(DayClose.user_id == user.id).order_by(col(DayClose.fecha_local))
        )
    )
    descansos = list(
        session.exec(
            select(RestPeriod).where(RestPeriod.user_id == user.id).order_by(col(RestPeriod.desde))
        )
    )
    # Lo importado de servicios externos es dato del usuario como cualquier otro: si no
    # saliera aquí, la exportación dejaría fuera justo la parte que viene de fuera.
    actividades = list(
        session.exec(
            select(ExternalActivity)
            .where(ExternalActivity.user_id == user.id)
            .order_by(col(ExternalActivity.comienzo))
        )
    )
    nombres = {h.id: h.nombre for h in habitos}

    return {
        # La versión permite que una herramienta que lea estos ficheros sepa contra qué
        # formato está: sin ella, cambiar una clave rompe en silencio lo que ya se exportó.
        "version": VERSION_EXPORT,
        "generado_en": utcnow().isoformat(),
        "usuario": {
            "username": user.username,
            "email": user.email,
            "display_name": user.display_name,
            "bio": user.bio,
            "timezone": user.timezone,
            "fecha_nacimiento": user.fecha_nacimiento.isoformat(),
            "creado_en": user.creado_en.isoformat(),
            "nivel": user.nivel,
            "liga": scoring.liga_de_nivel(user.nivel),
            "xp_total": user.xp_total,
            "hp_actual": str(user.hp_actual),
            "hp_max": user.hp_max,
            "racha_actual": user.racha_actual,
            "racha_maxima": user.racha_maxima,
            "coins": user.coins,
            "escudos_racha": user.escudos_racha,
            "estado_cuenta": str(user.estado_cuenta),
            "consentimiento_evidencia": user.consent_evidencia_en.isoformat()
            if user.consent_evidencia_en
            else None,
        },
        "habitos": [
            {
                "id": h.id,
                "nombre": h.nombre,
                "descripcion": h.descripcion,
                "criterio_exito": h.criterio_exito,
                "tipo_evidencia": str(h.tipo_evidencia),
                "dificultad": str(h.dificultad),
                "frecuencia": str(h.frecuencia),
                "dias_programados": h.dias_programados,
                "metrica_nombre": h.metrica_nombre,
                "metrica_unidad": h.metrica_unidad,
                "activo": h.activo,
                "activo_desde": _iso(h.activo_desde),
                "inactivo_desde": _iso(h.inactivo_desde),
                "archivado_en": _iso(h.archivado_en),
                "creado_en": h.creado_en.isoformat(),
            }
            for h in habitos
        ],
        "registros": [
            {
                "id": log.id,
                "habit_id": log.habit_id,
                "habito": nombres.get(log.habit_id),
                "fecha_local": log.fecha_local.isoformat(),
                "registrado_en": log.registrado_en.isoformat(),
                "tipo_evidencia": str(log.tipo_evidencia),
                "estado": str(log.estado),
                "evidencia_texto": log.evidencia_texto,
                # La clave, no una URL: sin firmar no abre nada, y una URL firmada dentro
                # de un fichero que el usuario guarda caducaría a los cinco minutos.
                "evidencia_key": log.evidencia_key,
                "evidencia_purgada": log.evidencia_purgada_en is not None,
                "valor_metrica": str(log.valor_metrica) if log.valor_metrica is not None else None,
                "nota": log.nota,
                "xp_otorgado": log.xp_otorgado,
            }
            for log in logs
        ],
        "cierres_de_dia": [
            {
                "fecha_local": c.fecha_local.isoformat(),
                "habitos_programados": c.habitos_programados,
                "habitos_cumplidos": c.habitos_cumplidos,
                "hp_antes": str(c.hp_antes),
                "hp_despues": str(c.hp_despues),
                "delta_hp": str(c.delta_hp),
                "racha_resultante": c.racha_resultante,
                "escudo_usado": c.escudo_usado,
                "xp_bonus": c.xp_bonus,
                "coins_otorgadas": c.coins_otorgadas,
                "en_descanso": c.en_descanso,
            }
            for c in cierres
        ],
        "actividades_importadas": [
            {
                "proveedor": str(a.proveedor),
                "externa_id": a.externa_id,
                "nombre": a.nombre,
                "deporte": a.deporte,
                "comienzo": a.comienzo.isoformat(),
                "fecha_local": a.fecha_local.isoformat(),
                "duracion_minutos": str(a.duracion_minutos),
                "distancia_km": str(a.distancia_km) if a.distancia_km is not None else None,
                "registro_id": a.habit_log_id,
            }
            for a in actividades
        ],
        "descansos": [
            {
                "desde": p.desde.isoformat(),
                "hasta": p.hasta.isoformat(),
                "dias": p.dias,
                "cancelado": p.cancelado,
            }
            for p in descansos
        ],
    }


def registros_csv(session: Session, user: User) -> str:
    """Los registros diarios en CSV, que es lo que una hoja de cálculo puede abrir.

    El JSON lo lleva todo; este fichero lleva lo que la gente quiere mirar: qué hizo cada
    día y cuánto.
    """
    datos = como_json(session, user)
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(
        [
            "fecha_local",
            "habito",
            "estado",
            "tipo_evidencia",
            "valor_metrica",
            "xp_otorgado",
            "nota",
        ]
    )
    for registro in datos["registros"]:
        escritor.writerow(
            [
                registro["fecha_local"],
                registro["habito"] or "",
                registro["estado"],
                registro["tipo_evidencia"],
                registro["valor_metrica"] or "",
                registro["xp_otorgado"],
                (registro["nota"] or "").replace("\n", " "),
            ]
        )
    return salida.getvalue()


def cierres_csv(session: Session, user: User) -> str:
    """El histórico de HP y racha día a día: la serie que permite reproducir el balance."""
    datos = como_json(session, user)
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(
        [
            "fecha_local",
            "habitos_programados",
            "habitos_cumplidos",
            "hp_antes",
            "hp_despues",
            "delta_hp",
            "racha",
            "en_descanso",
        ]
    )
    for cierre in datos["cierres_de_dia"]:
        escritor.writerow(
            [
                cierre["fecha_local"],
                cierre["habitos_programados"],
                cierre["habitos_cumplidos"],
                cierre["hp_antes"],
                cierre["hp_despues"],
                cierre["delta_hp"],
                cierre["racha_resultante"],
                "sí" if cierre["en_descanso"] else "no",
            ]
        )
    return salida.getvalue()
