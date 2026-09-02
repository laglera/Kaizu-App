"""Dificultad adaptativa: cuándo el listón de un hábito se ha quedado corto o largo.

Como `scoring`, este módulo es puro: recibe el histórico de un hábito en números y
devuelve una propuesta o nada. No toca la base de datos ni el reloj, y por eso se puede
probar el borde exacto de cada umbral sin montar un escenario (ADR-008).

**Propone, no aplica.** La decisión de subir de 30 a 35 minutos la toma la persona; el
sistema solo se da cuenta de que lleva tres semanas cumpliendo el 100%. Un ajuste
automático cambiaría el XP —la dificultad es un multiplicador— y reescribiría el criterio
de éxito de un hábito que su dueño no ha tocado (ADR-023).

**Dos formas de subir el listón, y el orden importa**:

1. Si el hábito mide algo (minutos, páginas, pasos), se sube **la meta de la métrica**.
   Es el ajuste que PROJECT.md describe —"si lleva 60 días corriendo 30 min, sugerir subir
   a 45"— y el que no toca el balance del juego.
2. Si no mide nada, lo único que queda es **la dificultad**, que sí cambia el XP. Se mueve
   un escalón, nunca dos: de fácil a medio, de medio a difícil, y en difícil ya no se
   propone nada.

Bajar el listón es la misma escalera al revés, y existe por una razón concreta: el hábito
que se falla dos de cada tres días resta HP todos los días y no enseña nada. Proponer
bajarlo es lo que evita que la respuesta sea archivarlo.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core import game
from app.models.enums import Difficulty, MotivoAjuste, SentidoAjuste

# La escalera de dificultad, de menor a mayor. Coincide con `game.DIFFICULTY_MULTIPLIERS`,
# que es lo que hace que subir un escalón sea también subir el XP.
ESCALERA: tuple[Difficulty, ...] = (Difficulty.FACIL, Difficulty.MEDIO, Difficulty.DIFICIL)

# Metas "redondas" según magnitud. Nadie se propone correr 34,5 minutos: el objetivo que
# se puede recordar sin mirarlo es el que se cumple, y una cifra con decimales delata que
# la ha puesto una máquina.
_PASOS_DE_REDONDEO: tuple[tuple[Decimal, Decimal], ...] = (
    (Decimal(20), Decimal(1)),  # menos de 20 → al entero
    (Decimal(200), Decimal(5)),  # menos de 200 → a múltiplos de 5
    (Decimal(2000), Decimal(50)),  # menos de 2000 → a múltiplos de 50
    (Decimal("Infinity"), Decimal(500)),  # 8.000 pasos → 9.000, no 9.200
)


@dataclass(frozen=True, slots=True)
class Historico:
    """Lo que se sabe de un hábito en la ventana de observación.

    `programados` son los días en que el hábito tocaba, no los días de calendario: un
    hábito de lunes a viernes no falla los sábados.
    """

    programados: int
    cumplidos: int
    dificultad: Difficulty
    meta_metrica: Decimal | None = None
    # Valores de la métrica registrados en la ventana, en cualquier orden.
    valores: tuple[Decimal, ...] = ()

    @property
    def ratio(self) -> float:
        return self.cumplidos / self.programados if self.programados else 0.0

    @property
    def media(self) -> Decimal | None:
        if not self.valores:
            return None
        return sum(self.valores, Decimal(0)) / Decimal(len(self.valores))


@dataclass(frozen=True, slots=True)
class Ajuste:
    """La propuesta. `None` en un campo significa "esto no se toca"."""

    sentido: SentidoAjuste
    motivo: MotivoAjuste
    dificultad_nueva: Difficulty | None
    meta_nueva: Decimal | None
    # Se guardan con la propuesta para poder enseñar el porqué: "has cumplido 20 de 21
    # días" convence, "el sistema sugiere subir" no.
    ratio_porcentaje: int
    dias_observados: int


def sugerir(historico: Historico) -> Ajuste | None:
    """La propuesta para este hábito, o `None` si no hay nada que proponer.

    Devolver `None` es el caso normal y no un fallo: un hábito que se cumple el 70% de los
    días está exactamente donde tiene que estar.
    """
    if historico.programados < game.ADAPTIVE_MIN_OBSERVACIONES:
        return None

    ratio = historico.ratio
    if ratio >= game.ADAPTIVE_RAISE_RATIO:
        return _subir(historico)
    if ratio <= game.ADAPTIVE_LOWER_RATIO:
        return _bajar(historico)
    return None


def _subir(historico: Historico) -> Ajuste | None:
    meta = _meta_mas_alta(historico)
    if meta is not None:
        return _ajuste(historico, SentidoAjuste.SUBIR, None, meta)

    escalon = _escalon(historico.dificultad, +1)
    if escalon is None:
        # Hábito difícil, sin métrica y cumplido a diario: no hay palanca que mover, y
        # inventarse una —"añade un hábito"— sería el sistema opinando sobre otra cosa.
        return None
    return _ajuste(historico, SentidoAjuste.SUBIR, escalon, None)


def _bajar(historico: Historico) -> Ajuste | None:
    if historico.meta_metrica is not None:
        meta = _redondear_meta(historico.meta_metrica * (Decimal(1) - game.ADAPTIVE_METRIC_STEP))
        # Una meta que se queda en cero deja de ser una meta. Cuando bajar ya no da margen,
        # lo que sobra es la dificultad.
        if meta > 0 and meta < historico.meta_metrica:
            return _ajuste(historico, SentidoAjuste.BAJAR, None, meta)

    escalon = _escalon(historico.dificultad, -1)
    if escalon is None:
        return None
    return _ajuste(historico, SentidoAjuste.BAJAR, escalon, None)


def _meta_mas_alta(historico: Historico) -> Decimal | None:
    """La meta que se propondría, o `None` si el hábito no mide nada que subir.

    Se calcula sobre **lo que la persona hace de verdad**, no sobre la meta antigua: quien
    tiene puestos 30 minutos y lleva tres semanas haciendo 50 no necesita que le propongan
    34,5. Cuando aún no hay meta, la primera propuesta es su propia media, que es la forma
    de poner un objetivo sin pedirle a nadie que se invente una cifra.
    """
    media = historico.media
    if media is None:
        return None

    if historico.meta_metrica is None:
        propuesta = _redondear_meta(media)
        return propuesta if propuesta > 0 else None

    base = max(media, historico.meta_metrica)
    propuesta = _redondear_meta(base * (Decimal(1) + game.ADAPTIVE_METRIC_STEP))
    # Con metas muy pequeñas el redondeo puede devolver la misma cifra. Proponer "sube de
    # 3 a 3" es peor que no proponer nada.
    return propuesta if propuesta > historico.meta_metrica else None


def _escalon(actual: Difficulty, paso: int) -> Difficulty | None:
    indice = ESCALERA.index(actual) + paso
    if not 0 <= indice < len(ESCALERA):
        return None
    return ESCALERA[indice]


def _redondear_meta(valor: Decimal) -> Decimal:
    """Redondea a una cifra que una persona se diría a sí misma."""
    for tope, paso in _PASOS_DE_REDONDEO:
        if valor < tope:
            return (valor / paso).quantize(Decimal(1), rounding=ROUND_HALF_UP) * paso
    return valor.quantize(Decimal(1), rounding=ROUND_HALF_UP)


def _ajuste(
    historico: Historico,
    sentido: SentidoAjuste,
    dificultad: Difficulty | None,
    meta: Decimal | None,
) -> Ajuste:
    return Ajuste(
        sentido=sentido,
        motivo=(
            MotivoAjuste.CUMPLIMIENTO_ALTO
            if sentido is SentidoAjuste.SUBIR
            else MotivoAjuste.CUMPLIMIENTO_BAJO
        ),
        dificultad_nueva=dificultad,
        meta_nueva=meta,
        ratio_porcentaje=round(100 * historico.ratio),
        dias_observados=historico.programados,
    )
