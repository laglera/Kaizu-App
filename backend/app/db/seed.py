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
from decimal import Decimal

from sqlmodel import Session, select

from app.core.logging import setup_logging
from app.db.session import engine
from app.models.enums import EvidenceType, HabitCategory
from app.models.habit import HabitTemplate

logger = logging.getLogger(__name__)

# (slug, nombre, descripción, categoría, criterio de éxito, evidencia, métrica, unidad, meta)
CATALOGO: tuple[tuple, ...] = (
    # --- Ejercicio ---
    (
        "correr-30-min",
        "Salir a correr",
        "Carrera continua, al ritmo que sea. Lo que cuenta es salir.",
        HabitCategory.EJERCICIO,
        "Al menos 30 minutos corriendo, sin contar pausas largas.",
        EvidenceType.FOTO,
        "Tiempo corriendo",
        "minutos",
        Decimal("30"),
    ),
    (
        "gimnasio",
        "Entrenar fuerza",
        "Sesión de fuerza en gimnasio o en casa.",
        HabitCategory.EJERCICIO,
        "Sesión completa de al menos 40 minutos.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("40"),
    ),
    (
        "caminar-8000",
        "Caminar 8.000 pasos",
        "Andar de verdad, no el paseo hasta el coche.",
        HabitCategory.EJERCICIO,
        "8.000 pasos o más en el día.",
        EvidenceType.FOTO,
        "Pasos",
        "pasos",
        Decimal("8000"),
    ),
    (
        "estiramientos",
        "Estirar o movilidad",
        "Diez minutos de estiramientos o movilidad articular.",
        HabitCategory.EJERCICIO,
        "Al menos 10 minutos de rutina completa.",
        EvidenceType.VIDEO,
        "Duración",
        "minutos",
        Decimal("10"),
    ),
    (
        "flexiones",
        "Serie de flexiones",
        "Las que salgan hoy, repartidas o del tirón.",
        HabitCategory.EJERCICIO,
        "Al menos 20 flexiones en el día.",
        EvidenceType.VIDEO,
        "Repeticiones",
        "flexiones",
        Decimal("20"),
    ),
    (
        "bici",
        "Ir en bici",
        "Al trabajo, a clase o a dar una vuelta. Cuenta el trayecto, no el paseo hasta el portal.",
        HabitCategory.EJERCICIO,
        "Al menos 20 minutos pedaleando.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("20"),
    ),
    (
        "nadar",
        "Nadar",
        "Piscina o mar, a tu ritmo.",
        HabitCategory.EJERCICIO,
        "Al menos 30 minutos en el agua, nadando.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("30"),
    ),
    (
        "subir-escaleras",
        "Subir por las escaleras",
        "Ni ascensor ni escaleras mecánicas en todo el día.",
        HabitCategory.EJERCICIO,
        "Ningún ascensor ni escalera mecánica hoy.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    # --- Salud ---
    (
        "beber-agua",
        "Beber 2 litros de agua",
        "Hidratación diaria, repartida a lo largo del día.",
        HabitCategory.SALUD,
        "2 litros de agua a lo largo del día.",
        EvidenceType.FOTO,
        "Agua",
        "litros",
        Decimal("2"),
    ),
    (
        "meditar",
        "Meditar",
        "Diez minutos de atención plena, guiada o en silencio.",
        HabitCategory.SALUD,
        "Sesión de al menos 10 minutos sin interrupciones.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("10"),
    ),
    (
        "sin-alcohol",
        "Día sin alcohol",
        "Ni una copa. Sirve tanto para reducir como para cortar del todo.",
        HabitCategory.SALUD,
        "Cero bebidas alcohólicas en el día.",
        EvidenceType.TEXTO,
        None,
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
        None,
        None,
        None,
    ),
    (
        "luz-natural",
        "Salir a la luz del día",
        "Quince minutos de luz natural, mejor por la mañana. Ordena el sueño.",
        HabitCategory.SALUD,
        "Al menos 15 minutos al aire libre con luz de día.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("15"),
    ),
    (
        "respiracion",
        "Respirar cinco minutos",
        "Cinco minutos de respiración lenta, cuando aprieta el día.",
        HabitCategory.SALUD,
        "Cinco minutos seguidos de respiración consciente.",
        EvidenceType.TEXTO,
        "Duración",
        "minutos",
        Decimal("5"),
    ),
    (
        "sin-cafeina-tarde",
        "Sin cafeína después de las 16:00",
        "El café de media tarde es el que se paga a las tres de la mañana.",
        HabitCategory.SALUD,
        "Ninguna bebida con cafeína después de las 16:00.",
        EvidenceType.TEXTO,
        None,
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
        None,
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
        "Raciones",
        "raciones",
        Decimal("5"),
    ),
    (
        "sin-ultraprocesados",
        "Día sin ultraprocesados",
        "Nada de bollería, snacks industriales ni refrescos azucarados.",
        HabitCategory.ALIMENTACION,
        "Ningún ultraprocesado en todo el día.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "desayuno-de-verdad",
        "Desayunar de verdad",
        "Sentado y con comida, no un café de camino.",
        HabitCategory.ALIMENTACION,
        "Un desayuno completo, sentado y sin prisa.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "comida-preparada",
        "Dejar la comida preparada",
        "El táper de mañana, hecho hoy. Es lo que decide lo que comerás.",
        HabitCategory.ALIMENTACION,
        "Al menos una comida lista para mañana.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "sin-azucar-anadido",
        "Día sin azúcar añadido",
        "Sin azúcar en el café, en la bebida ni en el postre.",
        HabitCategory.ALIMENTACION,
        "Ningún alimento con azúcar añadido en el día.",
        EvidenceType.TEXTO,
        None,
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
        "Sueño",
        "horas",
        Decimal("7"),
    ),
    (
        "acostarse-antes-medianoche",
        "Acostarse antes de las 00:00",
        "En la cama y con las luces apagadas antes de medianoche.",
        HabitCategory.SUENO,
        "Luces apagadas antes de las 00:00.",
        EvidenceType.FOTO,
        None,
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
        None,
        None,
        None,
    ),
    (
        "levantarse-a-la-hora",
        "Levantarse a la misma hora",
        "La hora de levantarse ordena el sueño más que la de acostarse.",
        HabitCategory.SUENO,
        "En pie a la hora fijada, sin repetir la alarma.",
        EvidenceType.FOTO,
        None,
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
        "Páginas",
        "páginas",
        Decimal("20"),
    ),
    (
        "leer-30-min",
        "Leer 30 minutos",
        "Media hora de lectura seguida, sin el móvil al lado.",
        HabitCategory.LECTURA,
        "30 minutos seguidos leyendo.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("30"),
    ),
    (
        "leer-antes-dormir",
        "Leer antes de dormir",
        "Diez páginas en la cama, en papel. Sustituye la pantalla por algo.",
        HabitCategory.LECTURA,
        "Al menos 10 páginas leídas antes de dormir.",
        EvidenceType.FOTO,
        "Páginas",
        "páginas",
        Decimal("10"),
    ),
    (
        "leer-en-otro-idioma",
        "Leer en otro idioma",
        "Diez minutos en el idioma que estás aprendiendo.",
        HabitCategory.LECTURA,
        "Al menos 10 minutos leyendo en otro idioma.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("10"),
    ),
    # --- Aprendizaje ---
    (
        "estudiar-idioma",
        "Estudiar un idioma",
        "Quince minutos de estudio real, no cinco de app en el metro.",
        HabitCategory.APRENDIZAJE,
        "15 minutos de estudio con material.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("15"),
    ),
    (
        "practicar-instrumento",
        "Practicar un instrumento",
        "Media hora con el instrumento, escalas incluidas.",
        HabitCategory.APRENDIZAJE,
        "30 minutos de práctica.",
        EvidenceType.VIDEO,
        "Duración",
        "minutos",
        Decimal("30"),
    ),
    (
        "escribir-codigo",
        "Programar algo propio",
        "Fuera del trabajo: tu proyecto, tu ejercicio, tu experimento.",
        HabitCategory.APRENDIZAJE,
        "30 minutos escribiendo código propio.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("30"),
    ),
    (
        "una-leccion",
        "Una lección del curso",
        "Un curso empezado y abandonado no enseña nada. Una lección al día sí.",
        HabitCategory.APRENDIZAJE,
        "Una lección completa terminada.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "repaso-tarjetas",
        "Repasar las tarjetas",
        "El repaso espaciado del día, hecho entero.",
        HabitCategory.APRENDIZAJE,
        "Toda la cola de repaso del día terminada.",
        EvidenceType.FOTO,
        "Tarjetas",
        "tarjetas",
        Decimal("30"),
    ),
    (
        "escribir-500-palabras",
        "Escribir 500 palabras",
        "Del tema que sea. Escribir a diario es el ejercicio, no el resultado.",
        HabitCategory.APRENDIZAJE,
        "500 palabras escritas hoy.",
        EvidenceType.TEXTO,
        "Palabras",
        "palabras",
        Decimal("500"),
    ),
    # --- Social ---
    (
        "llamar-a-alguien",
        "Llamar a alguien",
        "Una llamada de verdad a alguien que te importa. No un mensaje.",
        HabitCategory.SOCIAL,
        "Una llamada de al menos 5 minutos.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    (
        "quedar-en-persona",
        "Quedar en persona",
        "Ver a alguien cara a cara, aunque sea un café de veinte minutos.",
        HabitCategory.SOCIAL,
        "Un encuentro presencial con alguien.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "mensaje-de-gracias",
        "Dar las gracias a alguien",
        "Un mensaje concreto a una persona concreta, no un emoji.",
        HabitCategory.SOCIAL,
        "Un mensaje de agradecimiento enviado hoy.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    (
        "comer-acompanado",
        "Comer acompañado y sin móvil",
        "Una comida con alguien, con los móviles fuera de la mesa.",
        HabitCategory.SOCIAL,
        "Una comida entera acompañado y sin mirar el móvil.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    # --- Pantalla ---
    (
        "menos-2h-movil",
        "Menos de 2 horas de móvil",
        "Tiempo de uso por debajo de dos horas, según el propio teléfono.",
        HabitCategory.PANTALLA,
        "Menos de 120 minutos de uso en el día.",
        EvidenceType.FOTO,
        "Tiempo de uso",
        "minutos",
        Decimal("120"),
    ),
    (
        "sin-redes-sociales",
        "Día sin redes sociales",
        "Ni una app de redes abierta en todo el día.",
        HabitCategory.PANTALLA,
        "Cero aperturas de redes sociales.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "manana-sin-movil",
        "Primera hora sin móvil",
        "La primera hora del día sin tocar el teléfono.",
        HabitCategory.PANTALLA,
        "60 minutos desde despertarte sin mirar el móvil.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    (
        "sin-movil-en-la-mesa",
        "El móvil fuera de la mesa",
        "Comidas y cenas sin el teléfono delante.",
        HabitCategory.PANTALLA,
        "Ninguna comida del día con el móvil en la mesa.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    # --- Meta personal ---
    (
        "diario",
        "Escribir el diario",
        "Cinco líneas sobre el día. No hace falta que sean buenas.",
        HabitCategory.META_PERSONAL,
        "Una entrada escrita hoy.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    (
        "gratitud",
        "Tres cosas que agradezco",
        "Tres cosas concretas del día de hoy, no generalidades.",
        HabitCategory.META_PERSONAL,
        "Tres cosas escritas, concretas y de hoy.",
        EvidenceType.TEXTO,
        None,
        None,
        None,
    ),
    (
        "avanzar-proyecto",
        "Avanzar tu proyecto",
        "Treinta minutos en eso que llevas meses aplazando.",
        HabitCategory.META_PERSONAL,
        "30 minutos de trabajo real en el proyecto.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("30"),
    ),
    (
        "ordenar-15-min",
        "Ordenar 15 minutos",
        "Quince minutos de orden en casa. El antes y el después se ven.",
        HabitCategory.META_PERSONAL,
        "15 minutos de orden, con resultado visible.",
        EvidenceType.FOTO,
        "Duración",
        "minutos",
        Decimal("15"),
    ),
    (
        "anotar-gastos",
        "Anotar los gastos del día",
        "Lo que se mide se controla, y el dinero no es una excepción.",
        HabitCategory.META_PERSONAL,
        "Todos los gastos del día anotados.",
        EvidenceType.FOTO,
        None,
        None,
        None,
    ),
    (
        "planificar-manana",
        "Planificar mañana",
        "Tres tareas escritas antes de acostarte. Mañana se empieza sin decidir.",
        HabitCategory.META_PERSONAL,
        "Las tres tareas de mañana, escritas hoy.",
        EvidenceType.FOTO,
        None,
        None,
        None,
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
        metrica,
        unidad,
        meta,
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
                    metrica_nombre=metrica,
                    metrica_unidad=unidad,
                    meta_metrica=meta,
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
        existente.metrica_nombre = metrica
        existente.metrica_unidad = unidad
        existente.meta_metrica = meta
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
