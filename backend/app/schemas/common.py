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
    leagues: list[League]


class MediaLimitsResponse(BaseModel):
    max_photo_bytes: int
    max_video_bytes: int
    max_video_seconds: int
    evidence_retention_days: int
    min_signup_age: int
