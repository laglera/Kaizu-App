from datetime import timedelta

from freezegun import freeze_time

from app.core.security import create_token, decode_token, hash_password, verify_password


def test_password_hash_roundtrip():
    hashed = hash_password("contraseña-correcta")
    assert hashed != "contraseña-correcta"
    assert verify_password("contraseña-correcta", hashed)
    assert not verify_password("otra", hashed)


def test_access_token_roundtrip():
    claims = decode_token(create_token("42"))
    assert claims is not None
    assert claims["sub"] == "42"


def test_refresh_token_is_not_accepted_as_access():
    assert decode_token(create_token("42", "refresh"), expected_type="access") is None


def test_expired_token_is_rejected():
    with freeze_time("2026-01-01 10:00:00") as frozen:
        token = create_token("42")
        frozen.tick(timedelta(hours=2))
        assert decode_token(token) is None


def test_tampered_token_is_rejected():
    token = create_token("42")
    assert decode_token(token[:-4] + "aaaa") is None


def test_password_over_bcrypt_limit_is_rejected():
    """bcrypt trunca en 72 bytes en silencio: aceptarlo haría equivalentes dos secretos
    distintos con el mismo prefijo."""
    import pytest

    with pytest.raises(ValueError):
        hash_password("a" * 73)


def test_verify_tolerates_malformed_hash():
    assert not verify_password("x", "esto-no-es-un-hash")
