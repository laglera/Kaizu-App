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
# El límite de peticiones se apaga para la suite entera y lo enciende, a mano, solo quien
# lo está probando (`tests/test_ratelimit.py`). Diez logins por cinco minutos es un número
# pensado para una persona, y aquí hay cientos de tests que entran y salen en un segundo:
# dejarlo puesto haría fallar media suite por un motivo que no es el suyo.
os.environ.setdefault("RATE_LIMIT_BACKEND", "ninguno")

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


@pytest.fixture(name="bucket", autouse=True)
def bucket_fixture(monkeypatch):
    """Bucket en memoria.

    Los tests no hablan con S3 ni con MinIO: subir un objeto de verdad haría que la suite
    dependiera de un servicio levantado, que es justo lo que ADR-008 evita. Lo que sí se
    comprueba es el contrato —qué clave se guarda, que el objeto se borra cuando toca— y
    para eso basta con un diccionario.
    """
    from app.storage import client as storage

    objetos: dict[str, bytes] = {}

    def _subir(key, data, content_type):
        objetos[key] = data
        return key

    monkeypatch.setattr(storage, "upload_bytes", _subir)
    monkeypatch.setattr(
        storage, "signed_url", lambda key, ttl_seconds=None: f"https://firmada/{key}"
    )
    monkeypatch.setattr(storage, "delete_object", lambda key: objetos.pop(key, None))
    monkeypatch.setattr(storage, "delete_prefix", lambda prefix: 0)
    return objetos


@pytest.fixture(name="foto")
def foto_fixture():
    """Un JPEG real y pequeño. Lo genera Pillow porque el pHash y la normalización tienen
    que decodificarlo de verdad: unos bytes inventados no ejercitarían nada."""

    def _hacer(color: tuple[int, int, int] = (200, 30, 30), tamano: tuple[int, int] = (64, 48)):
        import io

        from PIL import Image

        buffer = io.BytesIO()
        imagen = Image.new("RGB", tamano, color)
        # Un degradado: una imagen de color plano da un dHash de ceros y dos fotos
        # cualesquiera parecerían la misma.
        for x in range(tamano[0]):
            for y in range(tamano[1]):
                imagen.putpixel((x, y), ((color[0] + x * 3) % 256, color[1], (color[2] + y) % 256))
        imagen.save(buffer, format="JPEG")
        return buffer.getvalue()

    return _hacer


@pytest.fixture(name="limitador")
def limitador_fixture(monkeypatch):
    """Enciende el contador de peticiones y lo deja vacío, antes y después.

    Vaciarlo al salir importa tanto como al entrar: el contador es un módulo global y una
    IP quemada por un test se la encontraría el siguiente.
    """
    from app.core import ratelimit
    from app.core.config import settings as ajustes

    monkeypatch.setattr(ajustes, "RATE_LIMIT_BACKEND", "memoria")
    monkeypatch.setattr(ajustes, "RATE_LIMIT_ENABLED", True)
    ratelimit.reiniciar()
    yield ratelimit
    ratelimit.reiniciar()
