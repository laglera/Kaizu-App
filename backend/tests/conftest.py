"""Fixtures compartidas.

Los tests corren contra SQLite en memoria (ADR-008): la lógica de HP/racha/XP y la de la
lista activa es pura y determinista, y así la suite se ejecuta sin levantar servicios. El
esquema real de Postgres lo valida el CI aplicando las migraciones contra un Postgres de
verdad.
"""

import os

os.environ.setdefault("ENV", "ci")
os.environ.setdefault("ANALYTICS_ENABLED", "false")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.setdefault("EMAIL_BACKEND", "console")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import Session, SQLModel, create_engine  # noqa: E402

from app.db.base import SQLModel as _RegistroDeModelos  # noqa: E402, F401
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from tests.factories import crear_usuario  # noqa: E402


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # SQLite ignora las claves ajenas salvo que se le pida lo contrario, y con ellas
    # apagadas un `ON DELETE CASCADE` que en Postgres borra filas aquí no hace nada: el
    # test del borrado de cuenta pasaría sin comprobar nada.
    @event.listens_for(engine, "connect")
    def _activar_claves_ajenas(dbapi_connection, _record):  # noqa: ANN001, ANN202
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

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


@pytest.fixture(name="user")
def user_fixture(session):
    return crear_usuario(session)


@pytest.fixture(name="auth_client")
def auth_client_fixture(client, user):
    """Cliente con el `Authorization` de un usuario ya registrado y verificado."""
    from app.core.security import create_token

    client.headers["Authorization"] = f"Bearer {create_token(str(user.id), 'access')}"
    return client
