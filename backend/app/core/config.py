"""Configuración central de la aplicación, leída de variables de entorno.

Toda la configuración vive aquí: ningún módulo lee `os.environ` por su cuenta.
Ver `.env.example` en la raíz del repo para la lista completa de variables.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Entorno ---
    ENV: Literal["local", "ci", "staging", "production"] = "local"
    DEBUG: bool = True
    APP_NAME: str = "Kaizu API"
    API_V1_PREFIX: str = "/api/v1"

    @computed_field
    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    # --- Base de datos ---
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "kaizu"
    POSTGRES_PASSWORD: str = "kaizu"
    POSTGRES_DB: str = "kaizu"
    DATABASE_URL: PostgresDsn | None = None

    @computed_field
    @property
    def sqlalchemy_url(self) -> str:
        """URL de conexión síncrona (psycopg 3)."""
        if self.DATABASE_URL:
            raw = str(self.DATABASE_URL)
            # Normaliza el driver: Railway/Render entregan `postgresql://` a secas.
            if raw.startswith("postgresql://"):
                raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)
            return raw
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    # --- Autenticación (JWT propio, ver ADR-002) ---
    JWT_SECRET_KEY: str = "cambiame-en-produccion-esto-no-es-un-secreto"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # --- CORS ---
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    EXTRA_CORS_ORIGINS: str = ""

    @computed_field
    @property
    def cors_origins(self) -> list[str]:
        extra = [o.strip() for o in self.EXTRA_CORS_ORIGINS.split(",") if o.strip()]
        return [self.FRONTEND_ORIGIN, *extra]

    # --- Almacenamiento de evidencia (S3/R2, ver ADR-003) ---
    STORAGE_ENDPOINT_URL: str | None = None  # None = AWS S3; R2/MinIO requieren endpoint
    STORAGE_REGION: str = "eu-central-1"  # jurisdicción UE obligatoria (RGPD)
    STORAGE_BUCKET: str = "kaizu-evidence-dev"
    STORAGE_ACCESS_KEY_ID: str = ""
    STORAGE_SECRET_ACCESS_KEY: str = ""
    STORAGE_SIGNED_URL_TTL_SECONDS: int = 300  # URLs firmadas de vida corta

    # --- Límites de media (DECISIONS.md §6.2) ---
    MAX_PHOTO_BYTES: int = 10 * 1024 * 1024
    MAX_VIDEO_BYTES: int = 50 * 1024 * 1024
    MAX_VIDEO_SECONDS: int = 30
    EVIDENCE_RETENTION_DAYS: int = 90

    # --- Cumplimiento (DECISIONS.md §6.1) ---
    MIN_SIGNUP_AGE: int = 16

    # --- Analítica de producto (PostHog, hosting UE) ---
    POSTHOG_API_KEY: str = ""
    POSTHOG_HOST: str = "https://eu.i.posthog.com"
    ANALYTICS_ENABLED: bool = False

    # --- Scheduler / cierre de día (DECISIONS.md §3) ---
    SCHEDULER_ENABLED: bool = False  # el worker se arranca como proceso propio
    DAY_CLOSE_HOUR_LOCAL: int = Field(default=4, ge=0, le=23)  # corte a las 04:00 locales
    SCHEDULER_TICK_MINUTE: int = 5  # minuto de cada hora en que barre zonas horarias

    # --- Observabilidad ---
    SENTRY_DSN: str = ""
    LOG_LEVEL: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
