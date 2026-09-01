"""Catálogo de logros: qué se puede desbloquear y con qué (Fase 3, tarea 5).

**El catálogo vive en código y no en la base de datos**, al revés que el de hábitos. La
diferencia no es un descuido: un hábito predefinido es texto que alguien puede querer
reescribir sin desplegar, mientras que un logro *es* su condición, y la condición es
código. Tener la mitad en una tabla y la mitad en un `if` garantiza que un día dejen de
coincidir.

**Sin valor monetario, solo estatus** (PROJECT.md §7). Ninguna insignia da coins, XP ni
ventajas: en cuanto desbloquear algo repartiera premio, el catálogo pasaría a ser una
lista de objetivos que compensa falsificar, y toda la Fase 3 está construida sobre que
falsificar no compense.

**Se conceden mirando el estado, no contando eventos.** Cada condición se resuelve
consultando la base de datos, así que se puede evaluar en cualquier momento y siempre da
la misma respuesta. Un contador de "veces que ha pasado X" habría que mantenerlo desde
todos los sitios donde X ocurre, y también desde los que lo deshacen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Logro:
    slug: str
    nombre: str
    descripcion: str
    # El nombre de la métrica que calcula `services/logros.py` y el umbral que hay que
    # alcanzar. Se guardan como datos y no como una función para que el catálogo se pueda
    # listar y enseñar sin ejecutarlo.
    metrica: str
    umbral: int


# Las métricas que sabe calcular el servicio. Un logro con una métrica que no esté aquí es
# un error de programación, y el test del catálogo lo caza antes de que llegue a desplegarse.
METRICAS: Final[tuple[str, ...]] = (
    "evidencias",
    "racha_maxima",
    "nivel",
    "dias_perfectos",
    "retos_ganados",
    "votos_emitidos",
    "temporadas_ganadas",
    "dias_en_clan",
)

CATALOGO: Final[tuple[Logro, ...]] = (
    # --- Constancia ---
    Logro(
        "primera-evidencia",
        "Primera prueba",
        "Registra tu primer hábito con evidencia.",
        "evidencias",
        1,
    ),
    Logro("cien-evidencias", "Centenar", "Cien hábitos demostrados.", "evidencias", 100),
    Logro("racha-7", "Una semana", "Siete días seguidos sin fallar.", "racha_maxima", 7),
    Logro("racha-30", "Un mes", "Treinta días seguidos sin fallar.", "racha_maxima", 30),
    Logro(
        "racha-100",
        "Cien días",
        "Cien días seguidos. Poca gente llega hasta aquí.",
        "racha_maxima",
        100,
    ),
    Logro(
        "dias-perfectos-10",
        "Diez de diez",
        "Diez días con todos los hábitos cumplidos.",
        "dias_perfectos",
        10,
    ),
    # --- Progreso ---
    Logro("nivel-5", "Nivel 5", "Llega al nivel 5.", "nivel", 5),
    Logro("nivel-10", "Nivel 10", "Llega al nivel 10.", "nivel", 10),
    Logro("nivel-25", "Nivel 25", "Llega al nivel 25.", "nivel", 25),
    # --- Comunidad (Fase 3) ---
    Logro("primer-clan", "Con gente", "Pasa una semana dentro de un clan.", "dias_en_clan", 7),
    Logro("jurado-10", "Buen juez", "Vota diez evidencias de tu clan.", "votos_emitidos", 10),
    Logro("primer-reto", "Duelista", "Gana tu primer reto.", "retos_ganados", 1),
    Logro("retos-5", "Invicto", "Gana cinco retos.", "retos_ganados", 5),
    Logro(
        "temporada-ganada",
        "Primero de división",
        "Acaba una temporada en el primer puesto.",
        "temporadas_ganadas",
        1,
    ),
)

POR_SLUG: Final[dict[str, Logro]] = {logro.slug: logro for logro in CATALOGO}
