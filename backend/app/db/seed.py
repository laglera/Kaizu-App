"""Catálogo de hábitos predefinidos.

Idempotente por `slug`: se puede ejecutar tantas veces como haga falta y solo inserta lo
que no existe, actualizando el resto. Por eso el catálogo vive aquí y no en una migración
de datos —cambiar la redacción de un criterio de éxito no debería ser una revisión de
Alembic— y por eso el slug es la identidad estable y no el nombre.

Uso: `python -m app.db.seed` (o `make seed`).

Criterio para incluir un hábito: **tiene que poder demostrarse**. "Ser más positivo" no
entra en el catálogo por muy buen propósito que sea; "escribir tres cosas que agradezco"
sí, porque produce evidencia.
"""

from __future__ import annotations

import logging

from sqlmodel import Session, select

from app.core.logging import setup_logging
from app.db.session import engine
from app.models.enums import Difficulty, EvidenceType, HabitCategory
from app.models.habit import HabitTemplate

logger = logging.getLogger(__name__)

# (slug, nombre, descripción, categoría, criterio de éxito, evidencia, dificultad,
#  métrica, unidad)
CATALOGO: tuple[tuple, ...] = (
    # --- Ejercicio ---
    (
        "correr-30-min",
        "Salir a correr",
        "Carrera continua, al ritmo que sea. Lo que cuenta es salir.",
        HabitCategory.EJERCICIO,
        "Al menos 30 minutos corriendo, sin contar pausas largas.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Tiempo corriendo",
        "minutos",
    ),
    (
        "gimnasio",
        "Entrenar fuerza",
        "Sesión de fuerza en gimnasio o en casa.",
        HabitCategory.EJERCICIO,
        "Sesión completa de al menos 40 minutos.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Duración",
        "minutos",
    ),
    (
        "caminar-8000",
        "Caminar 8.000 pasos",
        "Andar de verdad, no el paseo hasta el coche.",
        HabitCategory.EJERCICIO,
        "8.000 pasos o más en el día.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        "Pasos",
        "pasos",
    ),
    (
        "estiramientos",
        "Estirar o movilidad",
        "Diez minutos de estiramientos o movilidad articular.",
        HabitCategory.EJERCICIO,
        "Al menos 10 minutos de rutina completa.",
        EvidenceType.VIDEO,
        Difficulty.FACIL,
        "Duración",
        "minutos",
    ),
    # --- Salud ---
    (
        "beber-agua",
        "Beber 2 litros de agua",
        "Hidratación diaria, repartida a lo largo del día.",
        HabitCategory.SALUD,
        "2 litros de agua a lo largo del día.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        "Agua",
        "litros",
    ),
    (
        "meditar",
        "Meditar",
        "Diez minutos de atención plena, guiada o en silencio.",
        HabitCategory.SALUD,
        "Sesión de al menos 10 minutos sin interrupciones.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        "Duración",
        "minutos",
    ),
    (
        "sin-alcohol",
        "Día sin alcohol",
        "Ni una copa. Sirve tanto para reducir como para cortar del todo.",
        HabitCategory.SALUD,
        "Cero bebidas alcohólicas en el día.",
        EvidenceType.TEXTO,
        Difficulty.MEDIO,
        None,
        None,
    ),
    (
        "sin-tabaco",
        "Día sin fumar",
        "Ni un cigarro, ni vapeo.",
        HabitCategory.SALUD,
        "Cero cigarros y cero vapeo en el día.",
        EvidenceType.TEXTO,
        Difficulty.DIFICIL,
        None,
        None,
    ),
    # --- Alimentación ---
    (
        "cocinar-en-casa",
        "Cocinar en casa",
        "Preparar tu comida en lugar de pedirla o comprarla hecha.",
        HabitCategory.ALIMENTACION,
        "Al menos una comida principal cocinada por ti.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        None,
        None,
    ),
    (
        "cinco-frutas-verduras",
        "5 raciones de fruta y verdura",
        "Cinco raciones repartidas entre las comidas del día.",
        HabitCategory.ALIMENTACION,
        "5 raciones de fruta o verdura en el día.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Raciones",
        "raciones",
    ),
    (
        "sin-ultraprocesados",
        "Día sin ultraprocesados",
        "Nada de bollería, snacks industriales ni refrescos azucarados.",
        HabitCategory.ALIMENTACION,
        "Ningún ultraprocesado en todo el día.",
        EvidenceType.TEXTO,
        Difficulty.DIFICIL,
        None,
        None,
    ),
    # --- Sueño ---
    (
        "dormir-7h",
        "Dormir 7 horas",
        "Siete horas de sueño, no siete horas en la cama.",
        HabitCategory.SUENO,
        "Al menos 7 horas dormidas.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Sueño",
        "horas",
    ),
    (
        "acostarse-antes-medianoche",
        "Acostarse antes de las 00:00",
        "En la cama y con las luces apagadas antes de medianoche.",
        HabitCategory.SUENO,
        "Luces apagadas antes de las 00:00.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        None,
        None,
    ),
    (
        "sin-pantallas-antes-dormir",
        "Sin pantallas la última hora",
        "La hora previa a dormir, sin móvil, tele ni ordenador.",
        HabitCategory.SUENO,
        "Ninguna pantalla en los 60 minutos antes de acostarte.",
        EvidenceType.TEXTO,
        Difficulty.DIFICIL,
        None,
        None,
    ),
    # --- Lectura ---
    (
        "leer-20-paginas",
        "Leer 20 páginas",
        "Lectura de verdad: libro, no titulares.",
        HabitCategory.LECTURA,
        "20 páginas o más de un libro.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        "Páginas",
        "páginas",
    ),
    (
        "leer-30-min",
        "Leer 30 minutos",
        "Media hora seguida de lectura.",
        HabitCategory.LECTURA,
        "30 minutos de lectura sin interrupciones.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Duración",
        "minutos",
    ),
    # --- Aprendizaje ---
    (
        "estudiar-idioma",
        "Estudiar un idioma",
        "Sesión de estudio o práctica de un idioma.",
        HabitCategory.APRENDIZAJE,
        "Al menos 20 minutos de estudio o conversación.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Duración",
        "minutos",
    ),
    (
        "practicar-instrumento",
        "Practicar un instrumento",
        "Ensayo real, con el instrumento en las manos.",
        HabitCategory.APRENDIZAJE,
        "30 minutos de práctica.",
        EvidenceType.VIDEO,
        Difficulty.MEDIO,
        "Duración",
        "minutos",
    ),
    (
        "escribir-codigo",
        "Escribir código",
        "Avanzar en un proyecto propio o en un ejercicio.",
        HabitCategory.APRENDIZAJE,
        "Un commit o 30 minutos de trabajo real.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        "Duración",
        "minutos",
    ),
    # --- Social ---
    (
        "llamar-a-alguien",
        "Llamar a alguien que importa",
        "Una llamada de verdad, no un mensaje.",
        HabitCategory.SOCIAL,
        "Una llamada de al menos 10 minutos.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        None,
        None,
    ),
    (
        "quedar-en-persona",
        "Quedar en persona",
        "Ver a alguien cara a cara.",
        HabitCategory.SOCIAL,
        "Un encuentro presencial, aunque sea corto.",
        EvidenceType.FOTO,
        Difficulty.MEDIO,
        None,
        None,
    ),
    # --- Pantalla / dopamina ---
    (
        "menos-2h-movil",
        "Menos de 2 h de móvil",
        "Tiempo de uso total por debajo de dos horas.",
        HabitCategory.PANTALLA,
        "Menos de 120 minutos de uso según el propio móvil.",
        EvidenceType.FOTO,
        Difficulty.DIFICIL,
        "Uso de pantalla",
        "minutos",
    ),
    (
        "sin-redes-sociales",
        "Día sin redes sociales",
        "Ni abrirlas. Ninguna.",
        HabitCategory.PANTALLA,
        "Cero minutos en redes sociales.",
        EvidenceType.FOTO,
        Difficulty.DIFICIL,
        None,
        None,
    ),
    (
        "manana-sin-movil",
        "Primera hora sin móvil",
        "La primera hora del día, sin tocar el teléfono.",
        HabitCategory.PANTALLA,
        "60 minutos desde que te levantas sin usar el móvil.",
        EvidenceType.TEXTO,
        Difficulty.MEDIO,
        None,
        None,
    ),
    # --- Meta personal ---
    (
        "diario",
        "Escribir en el diario",
        "Unas líneas sobre el día. Privado, solo tuyo.",
        HabitCategory.META_PERSONAL,
        "Una entrada de al menos unas líneas.",
        EvidenceType.TEXTO,
        Difficulty.FACIL,
        None,
        None,
    ),
    (
        "gratitud",
        "Tres cosas que agradezco",
        "Anotar tres cosas concretas del día.",
        HabitCategory.META_PERSONAL,
        "Tres cosas escritas, concretas y del día de hoy.",
        EvidenceType.TEXTO,
        Difficulty.FACIL,
        None,
        None,
    ),
    (
        "avanzar-proyecto",
        "Avanzar en mi proyecto",
        "Ese proyecto que llevas meses aplazando.",
        HabitCategory.META_PERSONAL,
        "Al menos 30 minutos de trabajo con algo que enseñar al terminar.",
        EvidenceType.FOTO,
        Difficulty.DIFICIL,
        "Duración",
        "minutos",
    ),
    (
        "ordenar-15-min",
        "Ordenar 15 minutos",
        "Quince minutos de orden en casa. El antes y el después se ven.",
        HabitCategory.META_PERSONAL,
        "15 minutos de orden, con resultado visible.",
        EvidenceType.FOTO,
        Difficulty.FACIL,
        "Duración",
        "minutos",
    ),
)


def sembrar(session: Session) -> tuple[int, int]:
    """Inserta lo que falta y actualiza lo existente. Devuelve (creados, actualizados)."""
    creados = actualizados = 0
    # Un contador por categoría: el orden de presentación sale del orden de esta lista, de
    # modo que reordenar el catálogo es mover una tupla y no tocar números a mano.
    orden: dict[HabitCategory, int] = {}

    for (
        slug,
        nombre,
        descripcion,
        categoria,
        criterio,
        evidencia,
        dificultad,
        metrica,
        unidad,
    ) in CATALOGO:
        posicion = orden[categoria] = orden.get(categoria, 0) + 1
        existente = session.exec(select(HabitTemplate).where(HabitTemplate.slug == slug)).first()
        if existente is None:
            session.add(
                HabitTemplate(
                    slug=slug,
                    nombre=nombre,
                    descripcion=descripcion,
                    categoria=categoria,
                    criterio_exito=criterio,
                    tipo_evidencia=evidencia,
                    dificultad=dificultad,
                    metrica_nombre=metrica,
                    metrica_unidad=unidad,
                    orden=posicion,
                )
            )
            creados += 1
            continue

        existente.nombre = nombre
        existente.descripcion = descripcion
        existente.categoria = categoria
        existente.criterio_exito = criterio
        existente.tipo_evidencia = evidencia
        existente.dificultad = dificultad
        existente.metrica_nombre = metrica
        existente.metrica_unidad = unidad
        existente.orden = posicion
        existente.activo = True
        session.add(existente)
        actualizados += 1

    session.commit()
    return creados, actualizados


def main() -> None:
    setup_logging()
    with Session(engine) as session:
        creados, actualizados = sembrar(session)
    logger.info("Catálogo sembrado", extra={"creados": creados, "actualizados": actualizados})
    print(f"Catálogo: {creados} creados, {actualizados} actualizados.")


if __name__ == "__main__":
    main()
