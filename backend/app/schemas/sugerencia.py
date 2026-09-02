"""Contratos de la dificultad adaptativa (Fase 4, tarea 1)."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import Difficulty, MotivoAjuste, SentidoAjuste


class SugerenciaOut(BaseModel):
    """Una propuesta pendiente, ya redactada.

    Lleva el texto hecho y además las cifras sueltas. No es redundancia: el texto es lo
    que se lee, y los números son lo que la interfaz necesita para enseñar el antes y el
    después sin volver a componer la frase por su cuenta —y sin arriesgarse a redactarla
    distinto que la notificación.
    """

    id: int
    habit_id: int
    habito: str
    sentido: SentidoAjuste
    motivo: MotivoAjuste
    titulo: str
    texto: str
    dificultad_actual: Difficulty
    dificultad_nueva: Difficulty | None
    meta_actual: Decimal | None
    meta_nueva: Decimal | None
    metrica_nombre: str | None
    metrica_unidad: str | None
    ratio_porcentaje: int
    dias_observados: int
    creada_en: datetime


class SugerenciasOut(BaseModel):
    """Lo que hay pendiente, con la ventana que se ha mirado.

    `ventana_dias` viaja en la respuesta para que la interfaz pueda explicar de dónde sale
    la propuesta sin repetir la constante del backend: recalibrar el número no debe exigir
    un despliegue del frontend.
    """

    ventana_dias: int
    items: list[SugerenciaOut]
