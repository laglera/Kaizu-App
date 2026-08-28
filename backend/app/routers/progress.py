"""Boleta de 30 días, progreso de nivel y exportación de datos."""

import json
from dataclasses import asdict

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUser, SessionDep
from app.core import scoring
from app.schemas.stats import BoletaOut, MetricaHabitoOut, ProgresoNivelOut, PuntoDiarioOut
from app.services import export as export_service
from app.services import stats as stats_service

router = APIRouter(tags=["progreso"])


@router.get("/boleta", response_model=BoletaOut)
def boleta(
    session: SessionDep,
    user: CurrentUser,
    dias: int = Query(default=stats_service.VENTANA_DIAS, ge=7, le=365),
) -> BoletaOut:
    """Resumen acumulado del periodo: cumplimiento, XP, racha y métricas por hábito."""
    datos = stats_service.boleta(session, user, dias)
    return BoletaOut(
        desde=datos.desde,
        hasta=datos.hasta,
        dias_con_datos=datos.dias_con_datos,
        dias_perfectos=datos.dias_perfectos,
        dias_cumplidos=datos.dias_cumplidos,
        habitos_programados=datos.habitos_programados,
        habitos_cumplidos=datos.habitos_cumplidos,
        cumplimiento=datos.cumplimiento,
        xp_ganado=datos.xp_ganado,
        nivel=datos.nivel,
        liga=datos.liga,
        racha_actual=datos.racha_actual,
        racha_maxima=datos.racha_maxima,
        hp_actual=datos.hp_actual,
        hp_max=datos.hp_max,
        evidencias=datos.evidencias,
        serie=[PuntoDiarioOut(**asdict(p)) for p in datos.serie],
        por_habito=[
            MetricaHabitoOut(**asdict(m), porcentaje=m.porcentaje) for m in datos.por_habito
        ],
    )


@router.get("/progreso", response_model=ProgresoNivelOut)
def progreso(user: CurrentUser) -> ProgresoNivelOut:
    """Nivel y tramo de XP. Lo que dibuja la barra del HUD."""
    nivel, dentro, total = scoring.progreso_de_nivel(user.xp_total)
    return ProgresoNivelOut(
        nivel=nivel,
        liga=scoring.liga_de_nivel(nivel),
        xp_total=user.xp_total,
        xp_del_nivel=dentro,
        xp_para_siguiente=total,
    )


# --- Exportación (RGPD art. 20 y principio 5 de PROJECT.md §1) ---
#
# Tres formatos y no uno: el JSON es el que cumple la portabilidad —lo lleva todo y una
# máquina lo lee—, y los dos CSV son los que una persona abre en una hoja de cálculo sin
# instalar nada. Ofrecer solo el JSON es cumplir la norma y no cumplir la promesa.


@router.get("/export/datos.json")
def exportar_json(session: SessionDep, user: CurrentUser) -> Response:
    contenido = json.dumps(export_service.como_json(session, user), ensure_ascii=False, indent=2)
    return _descarga(contenido, "application/json", f"kaizu-{user.username}.json")


@router.get("/export/registros.csv")
def exportar_registros(session: SessionDep, user: CurrentUser) -> Response:
    return _descarga(
        export_service.registros_csv(session, user),
        "text/csv",
        f"kaizu-{user.username}-registros.csv",
    )


@router.get("/export/dias.csv")
def exportar_dias(session: SessionDep, user: CurrentUser) -> Response:
    return _descarga(
        export_service.cierres_csv(session, user),
        "text/csv",
        f"kaizu-{user.username}-dias.csv",
    )


def _descarga(contenido: str, tipo: str, nombre: str) -> Response:
    return Response(
        # El BOM no es decoración: sin él, Excel en Windows abre un CSV UTF-8 y enseña
        # "hábitos" como "hÃ¡bitos". Es la mitad de los usuarios de una app en español.
        content=("﻿" + contenido) if tipo == "text/csv" else contenido,
        media_type=f"{tipo}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )
