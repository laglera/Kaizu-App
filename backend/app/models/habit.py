"""Hábitos: plantilla de catálogo e instancia del usuario.

Son dos tablas y no una con `user_id` nullable (DECISIONS.md §4.2). Una plantilla es un
elemento de catálogo —tiene categoría y votos, no tiene racha ni dueño—; un hábito es la
instancia que el usuario configura y que en Fase 2 acumulará logs. Meterlas en la misma
tabla obliga a que la mitad de las columnas estén vacías en la mitad de las filas en
cuanto la Fase 4 deje que la comunidad proponga plantillas.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Index, Integer, Numeric, String
from sqlmodel import Field, Relationship, SQLModel

from app.db.types import StrEnumType, TZDateTime, utcnow
from app.models.enums import (
    Difficulty,
    EvidenceType,
    Frequency,
    HabitCategory,
    IntegrationProvider,
    MetricaExterna,
)

if TYPE_CHECKING:  # pragma: no cover
    from app.models.user import User

# Máscara de días de la semana: bit 0 = lunes … bit 6 = domingo. Un entero en lugar de
# siete booleanos o un array: se compara con una operación en el cierre de día, y es el
# mismo dato en Postgres y en SQLite (donde corre la suite).
TODOS_LOS_DIAS = 0b1111111
DIAS_LABORABLES = 0b0011111
FIN_DE_SEMANA = 0b1100000


def dias_a_mascara(dias: list[int]) -> int:
    """`[0, 2, 4]` (lunes, miércoles, viernes) -> máscara."""
    mascara = 0
    for dia in dias:
        if not 0 <= dia <= 6:
            raise ValueError(f"Día fuera de rango: {dia}")
        mascara |= 1 << dia
    return mascara


def mascara_a_dias(mascara: int) -> list[int]:
    return [dia for dia in range(7) if mascara & (1 << dia)]


class HabitTemplate(SQLModel, table=True):
    """Catálogo de hábitos predefinidos. Se siembra con `python -m app.db.seed`."""

    __tablename__ = "habit_template"

    id: int | None = Field(default=None, primary_key=True)
    # El slug es la identidad estable: el seed es idempotente contra él, así que renombrar
    # un hábito del catálogo no duplica la fila ni desvincula los hábitos que salieron de él.
    slug: str = Field(sa_column=Column(String(64), unique=True, index=True, nullable=False))
    nombre: str = Field(max_length=80)
    descripcion: str = Field(max_length=280)
    categoria: HabitCategory = Field(
        sa_column=Column(StrEnumType(HabitCategory, 24), nullable=False, index=True)
    )
    criterio_exito: str = Field(max_length=200)
    tipo_evidencia: EvidenceType = Field(
        sa_column=Column(StrEnumType(EvidenceType, 16), nullable=False)
    )
    dificultad: Difficulty = Field(
        default=Difficulty.MEDIO, sa_column=Column(StrEnumType(Difficulty, 16), nullable=False)
    )
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    # La meta que trae el catálogo ("8.000 pasos"), que el hábito hereda al crearse y la
    # dificultad adaptativa mueve después. Sin ella, cada usuario tendría que inventarse
    # su propio objetivo el primer día, que es justo lo que un catálogo evita.
    meta_metrica: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))
    # Fase 4: la comunidad propone y vota plantillas. El contador existe ya para no migrar
    # el catálogo entero cuando llegue.
    votos: int = Field(default=0, ge=0)
    activo: bool = Field(default=True, index=True)
    orden: int = Field(default=0, description="Orden de presentación dentro de su categoría")
    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )


class Habit(SQLModel, table=True):
    """Instancia configurada por un usuario, venga o no del catálogo."""

    __tablename__ = "habit"
    __table_args__ = (Index("ix_habit_user_activo", "user_id", "activo"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("user_account.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    # SET NULL y no CASCADE: retirar una plantilla del catálogo no puede borrar los hábitos
    # que la gente creó a partir de ella.
    template_id: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("habit_template.id", ondelete="SET NULL")),
    )

    nombre: str = Field(max_length=80)
    descripcion: str | None = Field(default=None, max_length=280)
    criterio_exito: str = Field(max_length=200)
    tipo_evidencia: EvidenceType = Field(
        sa_column=Column(StrEnumType(EvidenceType, 16), nullable=False)
    )
    dificultad: Difficulty = Field(
        default=Difficulty.MEDIO, sa_column=Column(StrEnumType(Difficulty, 16), nullable=False)
    )

    frecuencia: Frequency = Field(
        default=Frequency.DIARIO, sa_column=Column(StrEnumType(Frequency, 16), nullable=False)
    )
    # Sin esto, un hábito de "5 días/semana" generaría fallo los otros dos (DECISIONS.md §3).
    dias_programados: int = Field(default=TODOS_LOS_DIAS, ge=0, le=TODOS_LOS_DIAS)

    # "minutos", "páginas": sin nombre y unidad, la boleta de 30 días de Fase 2 no tiene
    # nada que sumar (DECISIONS.md §4.3).
    metrica_nombre: str | None = Field(default=None, max_length=40)
    metrica_unidad: str | None = Field(default=None, max_length=20)
    # El objetivo de esa métrica: "30 minutos", "20 páginas". Opcional, y no interviene en
    # el juego —registrar 25 minutos con la meta en 30 sigue contando el día—: es lo que
    # la dificultad adaptativa de Fase 4 propone mover, y lo que convierte "sube el listón"
    # en un número concreto que el usuario acepta o rechaza (ADR-023).
    meta_metrica: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))

    # --- Pertenencia a la lista activa (DECISIONS.md §2.4) ---
    activo: bool = Field(default=False)
    # Fechas *locales*, no instantes: son las que el cierre de día compara para decidir si
    # un hábito contaba un día concreto. Ambas se fijan al día siguiente del cambio, nunca
    # al día en curso, para que activar un hábito fácil a las 23:00 no salve el día.
    activo_desde: date | None = Field(default=None)
    inactivo_desde: date | None = Field(default=None)
    # Momento del último alta o baja de la lista activa: origen del cooldown de 7 días.
    cambio_activacion_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    # --- Verificación automática (Fase 4, tarea 2) ---
    # Con qué servicio se da por cumplido este hábito sin foto, y con qué condición. Los
    # tres campos van juntos o no va ninguno: una fuente sin umbral daría por bueno un
    # paseo de dos minutos, y un umbral sin fuente no lo comprueba nadie.
    verificacion_fuente: IntegrationProvider | None = Field(
        default=None, sa_column=Column(StrEnumType(IntegrationProvider, 16))
    )
    # El deporte tal como lo nombra el proveedor ("Run", "Ride"). Vacío = cualquiera.
    verificacion_deporte: str | None = Field(default=None, max_length=40)
    verificacion_metrica: MetricaExterna | None = Field(
        default=None, sa_column=Column(StrEnumType(MetricaExterna, 16))
    )
    # Mínimo para dar el hábito por hecho: minutos o kilómetros, según la métrica.
    verificacion_minimo: Decimal | None = Field(default=None, sa_column=Column(Numeric(10, 2)))

    # Archivar en lugar de borrar: si el hábito desaparece, la boleta de 30 días miente.
    archivado_en: datetime | None = Field(default=None, sa_column=Column(TZDateTime))

    creado_en: datetime = Field(
        default_factory=utcnow, sa_column=Column(TZDateTime, nullable=False)
    )
    actualizado_en: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(TZDateTime, nullable=False, onupdate=utcnow),
    )

    user: "User" = Relationship(back_populates="habits")

    @property
    def verificacion_activa(self) -> bool:
        """Si este hábito puede darse por cumplido con una actividad importada."""
        return (
            self.verificacion_fuente is not None
            and self.verificacion_metrica is not None
            and self.verificacion_minimo is not None
        )

    @property
    def archivado(self) -> bool:
        return self.archivado_en is not None

    def cuenta_el_dia(self, dia: date) -> bool:
        """Si este hábito estaba en la lista activa y programado un día local dado.

        Lo consumirá el cierre de día de Fase 2; vive aquí y no en el worker porque la
        respuesta depende solo de la fila.
        """
        if self.activo_desde is None or dia < self.activo_desde:
            return False
        if self.inactivo_desde is not None and dia >= self.inactivo_desde:
            return False
        return bool(self.dias_programados & (1 << dia.weekday()))
