"""Fixtures compartidas.

Los tests corren contra SQLite en memoria: la lógica de HP/racha/XP es pura y no necesita
Postgres, y así la suite se ejecuta en CI sin levantar servicios. Los tests que sí toquen
tipos específicos de Postgres (JSONB) se marcan con `@pytest.mark.postgres`.
"""

import os

os.environ.setdefault("ENV", "ci")
os.environ.setdefault("ANALYTICS_ENABLED", "false")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import Session, SQLModel, create_engine  # noqa: E402

from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="session")
def session_fixture(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session):
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
