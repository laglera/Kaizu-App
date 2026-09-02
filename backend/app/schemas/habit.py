"""Contratos del catálogo y de los hábitos del usuario."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.models.enums import (
    Difficulty,
    EvidenceType,
    Frequency,
    HabitCategory,
    IntegrationProvider,
    MetricaExterna,
)
from app.models.habit import TODOS_LOS_DIAS, dias_a_mascara, mascara_a_dias

# 0 = lunes … 6 = domingo, igual que `date.weekday()`.
DiaSemana = Annotated[int, Field(ge=0, le=6)]


class HabitTemplateOut(BaseModel):
    id: int
    slug: str
    nombre: str
    descripcion: str
    categoria: HabitCategory
    criterio_exito: str
    tipo_evidencia: EvidenceType
    dificultad: Difficulty
    metrica_nombre: str | None
    metrica_unidad: str | None
    meta_metrica: Decimal | None


class HabitOut(BaseModel):
    id: int
    template_id: int | None
    nombre: str
    descripcion: str | None
    criterio_exito: str
    tipo_evidencia: EvidenceType
    dificultad: Difficulty
    frecuencia: Frequency
    dias_programados: list[DiaSemana]
    metrica_nombre: str | None
    metrica_unidad: str | None
    meta_metrica: Decimal | None
    # Verificación automática (Fase 4): con qué se da por cumplido sin foto. `None` en
    # `verificacion_fuente` significa que este hábito se registra a mano, que es lo normal.
    verificacion_fuente: IntegrationProvider | None
    verificacion_deporte: str | None
    verificacion_metrica: MetricaExterna | None
    verificacion_minimo: Decimal | None
    activo: bool
    activo_desde: date | None
    inactivo_desde: date | None
    archivado: bool
    # Cuándo se podrá volver a mover este hábito dentro o fuera de la lista activa.
    # Se calcula en el servicio para que la interfaz pueda deshabilitar el botón en vez de
    # dejar que el usuario descubra el cooldown al recibir un 409.
    cooldown_hasta: datetime | None
    creado_en: datetime

    @classmethod
    def desde_modelo(cls, habit, cooldown_hasta: datetime | None = None) -> Self:  # noqa: ANN001
        return cls(
            id=habit.id,
            template_id=habit.template_id,
            nombre=habit.nombre,
            descripcion=habit.descripcion,
            criterio_exito=habit.criterio_exito,
            tipo_evidencia=habit.tipo_evidencia,
            dificultad=habit.dificultad,
            frecuencia=habit.frecuencia,
            dias_programados=mascara_a_dias(habit.dias_programados),
            metrica_nombre=habit.metrica_nombre,
            metrica_unidad=habit.metrica_unidad,
            meta_metrica=habit.meta_metrica,
            verificacion_fuente=habit.verificacion_fuente,
            verificacion_deporte=habit.verificacion_deporte,
            verificacion_metrica=habit.verificacion_metrica,
            verificacion_minimo=habit.verificacion_minimo,
            activo=habit.activo,
            activo_desde=habit.activo_desde,
            inactivo_desde=habit.inactivo_desde,
            archivado=habit.archivado,
            cooldown_hasta=cooldown_hasta,
            creado_en=habit.creado_en,
        )


class _HabitBase(BaseModel):
    descripcion: str | None = Field(default=None, max_length=280)
    dificultad: Difficulty = Difficulty.MEDIO
    frecuencia: Frequency = Frequency.DIARIO
    dias_programados: list[DiaSemana] | None = None
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    # El objetivo de la métrica ("30" minutos). Opcional incluso teniendo métrica: hay
    # hábitos que se miden sin perseguir una cifra, y obligar a ponerla convertiría un
    # dato útil en un campo que se rellena a boleo.
    meta_metrica: Decimal | None = Field(default=None, gt=0, le=Decimal(99999999))

    @property
    def mascara_dias(self) -> int:
        if self.dias_programados is None:
            return TODOS_LOS_DIAS
        return dias_a_mascara(self.dias_programados)

    @model_validator(mode="after")
    def coherencia_frecuencia_y_metrica(self) -> Self:
        if self.frecuencia is Frequency.PERSONALIZADO and not self.dias_programados:
            raise ValueError("Una frecuencia personalizada necesita al menos un día programado")
        if (
            self.frecuencia is Frequency.DIARIO
            and self.dias_programados is not None
            and sorted(self.dias_programados) != list(range(7))
        ):
            raise ValueError("Un hábito diario se programa todos los días")
        # Una métrica sin unidad no se puede mostrar en la boleta de 30 días, y una unidad
        # sin nombre no se puede etiquetar. O las dos, o ninguna.
        if bool(self.metrica_nombre) != bool(self.metrica_unidad):
            raise ValueError("La métrica necesita nombre y unidad, o ninguno de los dos")
        # Una meta sin métrica no se puede ni etiquetar ni comparar con nada.
        if self.meta_metrica is not None and not self.metrica_nombre:
            raise ValueError("El objetivo necesita una métrica que medir")
        return self


class HabitCreate(_HabitBase):
    """Hábito custom, definido por el usuario de cero."""

    nombre: str = Field(min_length=3, max_length=80)
    criterio_exito: str = Field(min_length=3, max_length=200)
    tipo_evidencia: EvidenceType
    # Añadirlo directamente a la lista activa es lo habitual en el onboarding; se separa
    # para que crear un hábito "para más adelante" no consuma una plaza ni dispare el
    # cooldown.
    activar: bool = True


class HabitFromTemplate(_HabitBase):
    """Hábito creado desde el catálogo. Todo lo no indicado se hereda de la plantilla."""

    template_id: int
    nombre: str | None = Field(default=None, min_length=3, max_length=80)
    criterio_exito: str | None = Field(default=None, min_length=3, max_length=200)
    tipo_evidencia: EvidenceType | None = None
    dificultad: Difficulty | None = None  # type: ignore[assignment]
    activar: bool = True


class HabitUpdate(BaseModel):
    """Edición de un hábito ya creado.

    No incluye `activo`: entrar y salir de la lista activa tiene cooldown y fecha de
    efecto, y se hace por sus propios endpoints (`/activar`, `/desactivar`).
    """

    nombre: str | None = Field(default=None, min_length=3, max_length=80)
    descripcion: str | None = Field(default=None, max_length=280)
    criterio_exito: str | None = Field(default=None, min_length=3, max_length=200)
    tipo_evidencia: EvidenceType | None = None
    dificultad: Difficulty | None = None
    frecuencia: Frequency | None = None
    dias_programados: list[DiaSemana] | None = None
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    meta_metrica: Decimal | None = Field(default=None, gt=0, le=Decimal(99999999))


class ActiveHabitsSummary(BaseModel):
    """Estado de la lista activa: lo que el onboarding necesita para guiar al usuario."""

    activos: int
    minimo: int
    maximo: int
    puede_activar_mas: bool
    cumple_minimo: bool
    # Cuántos hábitos activos se marcan sin demostrar nada, y cuántos caben (ADR-028).
    # Viaja en la respuesta para que el formulario pueda explicar la regla antes de que el
    # usuario la descubra con un 409.
    sin_evidencia: int
    max_sin_evidencia: int
