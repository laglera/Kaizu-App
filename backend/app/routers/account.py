"""Modo descanso y tienda de monedas: lo que el usuario gestiona sobre su propio juego."""

from dataclasses import asdict

from fastapi import APIRouter, status

from app.api.deps import SessionDep, UnblockedUser
from app.schemas.game import (
    ArticuloOut,
    CompraRequest,
    DescansoRequest,
    PeriodoDescansoOut,
    SaldoDescansoOut,
)
from app.schemas.user import UserMe
from app.services import rest as rest_service
from app.services import shop as shop_service
from app.services import users as users_service

router = APIRouter(tags=["cuenta"])


def _periodo(p) -> PeriodoDescansoOut:  # noqa: ANN001
    return PeriodoDescansoOut(
        id=p.id, desde=p.desde, hasta=p.hasta, dias=p.dias, cancelado=p.cancelado
    )


# --- Modo descanso (DECISIONS.md §2.6) ---
#
# Pide cuenta desbloqueada: el descanso congela el HP, y permitir activarlo con la cuenta
# ya bloqueada lo convertiría en la salida barata del bloqueo. La salida es completar un
# día, y esa sigue estando abierta.


@router.get("/descanso", response_model=SaldoDescansoOut)
def saldo_descanso(session: SessionDep, user: UnblockedUser) -> SaldoDescansoOut:
    saldo = rest_service.saldo(session, user)
    return SaldoDescansoOut(
        disponibles=saldo.disponibles,
        usados=saldo.usados,
        total_anual=saldo.total_anual,
        primer_dia_solicitable=saldo.primer_dia_solicitable,
        periodos=[_periodo(p) for p in saldo.periodos],
    )


@router.post("/descanso", response_model=PeriodoDescansoOut, status_code=status.HTTP_201_CREATED)
def pedir_descanso(
    datos: DescansoRequest, session: SessionDep, user: UnblockedUser
) -> PeriodoDescansoOut:
    """Congela HP y racha en un rango de días. Con 24 h de antelación, no menos."""
    return _periodo(rest_service.solicitar(session, user, datos.desde, datos.hasta))


@router.delete("/descanso/{periodo_id}", response_model=PeriodoDescansoOut)
def cancelar_descanso(
    periodo_id: int, session: SessionDep, user: UnblockedUser
) -> PeriodoDescansoOut:
    return _periodo(rest_service.cancelar(session, user, periodo_id))


# --- Tienda (DECISIONS.md §2.5) ---


@router.get("/tienda", response_model=list[ArticuloOut])
def catalogo(user: UnblockedUser) -> list[ArticuloOut]:
    return [ArticuloOut(**asdict(a)) for a in shop_service.catalogo(user)]


@router.post("/tienda/comprar", response_model=UserMe)
def comprar(datos: CompraRequest, session: SessionDep, user: UnblockedUser) -> UserMe:
    """Devuelve el perfil entero y no solo el saldo: el HUD lo repinta de una vez."""
    actualizado = shop_service.comprar(session, user, datos.codigo)
    return users_service.a_privado(session, actualizado)
