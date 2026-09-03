"""Boleta de 30 días, progreso de nivel y exportación de datos."""

import json
from dataclasses import asdict

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUser, SessionDep
from app.core import scoring
from app.core.premium import ANALITICA_DIAS_GRATIS
from app.schemas.analitica import (
    AnaliticaOut,
    DiaCalendarioOut,
    DiaSemanaOut,
    SemanaOut,
    TendenciaHabitoOut,
)
from app.schemas.stats import BoletaOut, MetricaHabitoOut, ProgresoNivelOut, PuntoDiarioOut
from app.services import analitica as analitica_service
from app.services import export as export_service
from app.services import premium as premium_service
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


@router.get("/analitica", response_model=AnaliticaOut)
def analitica(
    session: SessionDep,
    user: CurrentUser,
    # La ventana por defecto es la gratuita: quien no paga tiene que encontrarse la
    # pantalla funcionando, no un 403 nada más entrar. Pedir más es una elección explícita.
    dias: int = Query(default=ANALITICA_DIAS_GRATIS, ge=7, le=365),
) -> AnaliticaOut:
    """Tendencia, comparación con el periodo anterior y desglose por día y por hábito.

    Separada de la boleta y no una versión con más campos: la boleta es la foto de un mes
    y esto es la evolución. Mezclarlas obligaría a calcular las series largas cada vez que
    alguien abre el resumen del mes, que es la pantalla que más se visita.

    Las ventanas de más de un mes son premium desde la Fase 5 (ADR-029). El mes entero
    sigue siendo de todos, y la exportación —que es un derecho— también.
    """
    premium_service.ventana_permitida(session, user, dias)
    datos = analitica_service.analitica(session, user, dias)
    return AnaliticaOut(
        desde=datos.desde,
        hasta=datos.hasta,
        dias=datos.dias,
        dias_con_datos=datos.dias_con_datos,
        cumplimiento=datos.cumplimiento,
        cumplimiento_anterior=datos.cumplimiento_anterior,
        delta_cumplimiento=datos.delta_cumplimiento,
        dias_perfectos=datos.dias_perfectos,
        xp_ganado=datos.xp_ganado,
        xp_anterior=datos.xp_anterior,
        evidencias=datos.evidencias,
        mejor_dia=_dia_semana(datos.mejor_dia),
        peor_dia=_dia_semana(datos.peor_dia),
        semanas=[
            SemanaOut(
                inicio=s.inicio,
                programados=s.programados,
                cumplidos=s.cumplidos,
                porcentaje=s.porcentaje,
                xp=s.xp,
                dias_con_datos=s.dias_con_datos,
            )
            for s in datos.semanas
        ],
        por_dia_semana=[_dia_semana(d) for d in datos.por_dia_semana],
        calendario=[
            DiaCalendarioOut(
                fecha=d.fecha,
                programados=d.programados,
                cumplidos=d.cumplidos,
                porcentaje=d.porcentaje,
                en_descanso=d.en_descanso,
            )
            for d in datos.calendario
        ],
        por_habito=[
            TendenciaHabitoOut(
                habit_id=h.habit_id,
                nombre=h.nombre,
                porcentaje=h.porcentaje,
                porcentaje_anterior=h.porcentaje_anterior,
                delta=h.delta,
                cumplidos=h.cumplidos,
                programados=h.programados,
                metrica_nombre=h.metrica_nombre,
                metrica_unidad=h.metrica_unidad,
                metrica_total=h.metrica_total,
            )
            for h in datos.por_habito
        ],
    )


def _dia_semana(punto) -> DiaSemanaOut | None:  # noqa: ANN001
    if punto is None:
        return None
    return DiaSemanaOut(
        dia=punto.dia,
        nombre=punto.nombre,
        programados=punto.programados,
        cumplidos=punto.cumplidos,
        porcentaje=punto.porcentaje,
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


@router.get("/export/semanas.csv")
def exportar_semanas(session: SessionDep, user: CurrentUser) -> Response:
    """El agregado semanal: el resumen con el que alguien dibuja su propia gráfica."""
    return _descarga(
        analitica_service.semanas_csv(session, user),
        "text/csv",
        f"kaizu-{user.username}-semanas.csv",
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
