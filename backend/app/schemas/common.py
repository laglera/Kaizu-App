"""Schemas compartidos de respuesta."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    env: str
    app: str


class ReadyResponse(BaseModel):
    status: str
    database: bool


class MediaLimitsResponse(BaseModel):
    max_photo_bytes: int
    max_video_bytes: int
    max_video_seconds: int
    evidence_retention_days: int
    min_signup_age: int
