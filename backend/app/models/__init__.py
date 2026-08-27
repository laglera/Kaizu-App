"""Modelos de datos.

Este paquete importa todos los modelos. Es deliberado: las relaciones de SQLAlchemy se
declaran por nombre (`Relationship(back_populates=...)` con `"User"` entre comillas) y
solo se resuelven cuando la clase referida ya está registrada. Sin esto, un script que
importe solo `app.models.habit` revienta al primer `select`, y el fallo aparece lejos de
su causa. Importando aquí, tocar cualquier modelo los registra todos.
"""

from app.models.habit import Habit, HabitTemplate
from app.models.scheduler_run import SchedulerRun
from app.models.token import OneTimeToken, RefreshToken
from app.models.user import User

__all__ = ["Habit", "HabitTemplate", "OneTimeToken", "RefreshToken", "SchedulerRun", "User"]
