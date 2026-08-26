"""Motor y sesiones de SQLModel/SQLAlchemy."""

from collections.abc import Generator

from sqlalchemy import Engine
from sqlmodel import Session, create_engine

from app.core.config import settings

engine: Engine = create_engine(
    settings.sqlalchemy_url,
    echo=settings.DB_ECHO,
    pool_pre_ping=True,  # reconecta si el pooler del proveedor cortó la conexión
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
)


def get_session() -> Generator[Session, None, None]:
    """Dependencia de FastAPI: una sesión por request, cerrada al terminar."""
    with Session(engine) as session:
        yield session
