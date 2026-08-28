"""Configuración pública que el frontend necesita conocer.

Las reglas del juego se sirven desde el backend en lugar de duplicarse en el cliente:
recalibrar el balance no debe exigir un despliegue del frontend.
"""

from fastapi import APIRouter

from app.core import game
from app.core.config import settings
from app.schemas.common import GameRulesResponse, MediaLimitsResponse
from app.services.shop import MAX_ESCUDOS

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/game-rules", response_model=GameRulesResponse)
def game_rules() -> GameRulesResponse:
    return GameRulesResponse(
        hp_max=game.HP_MAX,
        damage_full_fail_day=float(game.DAMAGE_FULL_FAIL_DAY),
        heal_full_success_day=float(game.HEAL_FULL_SUCCESS_DAY),
        hp_on_unblock=game.HP_ON_UNBLOCK,
        xp_per_habit=game.XP_PER_HABIT,
        xp_perfect_day_bonus=game.XP_PERFECT_DAY_BONUS,
        max_level=game.MAX_LEVEL,
        min_active_habits=game.MIN_ACTIVE_HABITS,
        max_active_habits=game.MAX_ACTIVE_HABITS,
        habit_change_cooldown_days=game.HABIT_CHANGE_COOLDOWN_DAYS,
        xp_level_base=game.XP_LEVEL_BASE,
        xp_level_step=game.XP_LEVEL_STEP,
        streak_bonus_per_week=float(game.STREAK_BONUS_PER_WEEK),
        streak_bonus_cap=float(game.STREAK_BONUS_CAP),
        difficulty_multipliers={k: float(v) for k, v in game.DIFFICULTY_MULTIPLIERS.items()},
        coins_perfect_day=game.COINS_PERFECT_DAY,
        coins_level_up=game.COINS_LEVEL_UP,
        streak_shield_cost=game.COST_STREAK_SHIELD,
        max_streak_shields=MAX_ESCUDOS,
        rest_days_per_year=game.REST_DAYS_PER_YEAR,
        rest_mode_notice_hours=game.REST_MODE_NOTICE_HOURS,
        hp_low_threshold=game.HP_LOW_THRESHOLD,
        leagues=[{"name": n, "from_level": a, "to_level": b} for n, a, b in game.LEAGUES],
    )


@router.get("/media-limits", response_model=MediaLimitsResponse)
def media_limits() -> MediaLimitsResponse:
    return MediaLimitsResponse(
        max_photo_bytes=settings.MAX_PHOTO_BYTES,
        max_video_bytes=settings.MAX_VIDEO_BYTES,
        max_video_seconds=settings.MAX_VIDEO_SECONDS,
        evidence_retention_days=settings.EVIDENCE_RETENTION_DAYS,
        min_signup_age=settings.MIN_SIGNUP_AGE,
    )
