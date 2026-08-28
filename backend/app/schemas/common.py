"""Schemas compartidos de respuesta."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    env: str
    app: str


class ReadyResponse(BaseModel):
    status: str
    database: bool


class League(BaseModel):
    name: str
    from_level: int
    to_level: int


class GameRulesResponse(BaseModel):
    hp_max: int
    damage_full_fail_day: float
    heal_full_success_day: float
    hp_on_unblock: int
    xp_per_habit: int
    xp_perfect_day_bonus: int
    max_level: int
    min_active_habits: int
    max_active_habits: int
    habit_change_cooldown_days: int
    # Fase 2: el frontend las necesita para explicar la mecánica sin duplicar las cifras.
    xp_level_base: int
    xp_level_step: int
    streak_bonus_per_week: float
    streak_bonus_cap: float
    difficulty_multipliers: dict[str, float]
    coins_perfect_day: int
    coins_level_up: int
    streak_shield_cost: int
    max_streak_shields: int
    rest_days_per_year: int
    rest_mode_notice_hours: int
    hp_low_threshold: int
    leagues: list[League]


class MediaLimitsResponse(BaseModel):
    max_photo_bytes: int
    max_video_bytes: int
    max_video_seconds: int
    evidence_retention_days: int
    min_signup_age: int
