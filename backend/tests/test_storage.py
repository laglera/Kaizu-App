import pytest

from app.storage.client import build_evidence_key, validate_media


def test_evidence_key_is_prefixed_by_user():
    """El prefijo por usuario es lo que hace posible el borrado en cascada real (RGPD)."""
    key = build_evidence_key(7, 99, "foto.JPG")
    assert key.startswith("evidence/7/99/")
    assert key.endswith(".jpg")


def test_evidence_key_is_unique_per_upload():
    a = build_evidence_key(7, 99, "foto.jpg")
    b = build_evidence_key(7, 99, "foto.jpg")
    assert a != b


def test_evidence_key_handles_extensionless_filename():
    assert build_evidence_key(7, 99, "captura").endswith(".bin")


def test_validate_media_accepts_photo_within_limit():
    assert validate_media("image/jpeg", 5 * 1024 * 1024) == "photo"


def test_validate_media_rejects_oversized_photo():
    with pytest.raises(ValueError, match="supera el límite"):
        validate_media("image/jpeg", 11 * 1024 * 1024)


def test_validate_media_rejects_unknown_type():
    with pytest.raises(ValueError, match="no admitido"):
        validate_media("application/pdf", 1024)


def test_video_limit_is_higher_than_photo_limit():
    assert validate_media("video/mp4", 40 * 1024 * 1024) == "video"
    with pytest.raises(ValueError):
        validate_media("video/mp4", 60 * 1024 * 1024)
