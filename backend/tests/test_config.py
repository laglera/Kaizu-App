"""La configuración mal puesta no puede repetir el valor en el error.

Ese error para el arranque y acaba en el log del hosting, y casi todo lo que se configura
es secreto. Así se filtró una contraseña de la base de datos el 10 de septiembre: pegada
sola en `DATABASE_URL`, y copiada entera en el log por el error de validación.
"""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

SECRETO = "npg_contrasena_de_mentira"


def test_el_error_no_repite_el_valor(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", SECRETO)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert SECRETO not in str(error.value)


def test_el_error_sigue_diciendo_que_variable_falla(monkeypatch):
    # Sin el valor hay que poder arreglarlo igual: el nombre y el motivo bastan.
    monkeypatch.setenv("DATABASE_URL", SECRETO)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert "DATABASE_URL" in str(error.value)
    assert "valid URL" in str(error.value)
