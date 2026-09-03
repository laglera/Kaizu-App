"""Qué es premium y, sobre todo, qué no lo es (Fase 5, PROJECT.md §7 tarea 1).

Módulo puro, sin base de datos ni FastAPI, igual que `core/game.py`: esto es el contrato
del producto y tiene que poder leerse —y probarse— sin levantar nada.

**La regla, y no hay excepciones: premium no compra ventaja de juego.** Ni XP, ni HP, ni
racha, ni posición en la liga, ni resultado de un reto, ni una insignia. El motivo no es
moral, es de producto: el día en que la clasificación de la liga se pueda mejorar pagando,
la clasificación deja de significar nada para todo el mundo, también para quien paga. Y
PROJECT.md descarta el modelo de apuestas justamente para no tener que discutir esto.

Lo que queda cuando se aplica esa regla es corto y se dice claro en `BENEFICIOS`: mirar
tus propios datos más atrás, cambiar el color de la aplicación y que se note quién paga la
factura. `NO_INCLUIDO` es la otra mitad del contrato: la lista de cosas que PROJECT.md
proponía como candidatas y que se han rechazado, con el motivo de cada una. Está aquí y no
solo en un ADR porque la interfaz la enseña: es más honesto decir qué no se vende que
dejar que alguien lo suponga.
"""

from dataclasses import dataclass
from typing import Final

# --- Ventanas de la analítica (Fase 4, tarea 3) ---
# Lo que ve cualquiera: el mes. Es la ventana de la boleta, la que responde a "cómo llevo
# el mes" y la única que hace falta para jugar. Las otras dos —el trimestre y el año— son
# la pregunta de quien ya lleva tiempo, y son las que se pagan.
ANALITICA_DIAS_GRATIS: Final[int] = 30

# --- Precios ---
# No están aquí. El precio lo dice Stripe y se lee de allí en cada consulta (ADR-030):
# dos sitios donde escribir un importe son dos sitios que pueden discrepar, y anunciar un
# precio distinto del que se cobra no es un fallo de interfaz, es un problema legal.


@dataclass(frozen=True, slots=True)
class Beneficio:
    codigo: str
    titulo: str
    descripcion: str


@dataclass(frozen=True, slots=True)
class Rechazado:
    titulo: str
    motivo: str


BENEFICIOS: Final[tuple[Beneficio, ...]] = (
    Beneficio(
        codigo="analitica_completa",
        titulo="Tu historia entera",
        descripcion=(
            "La analítica de 90 días y de un año, con la comparación contra el periodo "
            "anterior. Sin premium ves el último mes, que es el que necesitas para jugar."
        ),
    ),
    Beneficio(
        codigo="temas",
        titulo="El color de la aplicación",
        descripcion=(
            "Cuatro temas para la interfaz. Solo cambia el color de marca: el naranja de "
            "la racha y el rojo del HP son los mismos para todo el mundo, porque el HUD "
            "tiene que leerse igual en cualquier pantalla."
        ),
    ),
    Beneficio(
        codigo="distintivo",
        titulo="Un distintivo en tu perfil",
        descripcion=(
            "Tus compañeros de clan ven que pagas la factura. No da monedas, ni XP, ni "
            "voto extra en el jurado: es exactamente lo mismo que una insignia."
        ),
    ),
)

NO_INCLUIDO: Final[tuple[Rechazado, ...]] = (
    Rechazado(
        titulo="Escudos de racha",
        motivo=(
            "Sería pagar por no fallar. Fallar es la mitad del juego: si se puede comprar "
            "la salida, la racha deja de medir nada."
        ),
    ),
    Rechazado(
        titulo="Clanes más grandes o varios a la vez",
        motivo=(
            "El tamaño del clan no es un límite técnico, es lo que hace que el jurado "
            "funcione y que la gente se conozca. Y lo pagaría una persona para cambiárselo "
            "a las otras cinco."
        ),
    ),
    Rechazado(
        titulo="Más hábitos activos o más retos a la vez",
        motivo=(
            "Más hábitos es más XP, y más XP es mejor puesto en la liga. Eso es vender "
            "ventaja con otro nombre."
        ),
    ),
    Rechazado(
        titulo="Más días de descanso",
        motivo="Los días de descanso congelan el HP y la racha. Es ventaja de juego.",
    ),
    Rechazado(
        titulo="Exportar tus datos",
        motivo=(
            "La portabilidad es un derecho del RGPD, no un extra. El JSON y los CSV son "
            "gratis y lo seguirán siendo."
        ),
    ),
    Rechazado(
        titulo="Guardar tus fotos más tiempo",
        motivo=(
            "La evidencia se borra a los 90 días porque es lo correcto, no porque no "
            "quepa. Cobrar por conservar datos personales invierte el principio entero."
        ),
    ),
    Rechazado(
        titulo="Soporte prioritario",
        motivo=(
            "No hay dos colas de soporte: hay una persona contestando correos. Prometer "
            "prioridad sería vender algo que no existe."
        ),
    ),
)
