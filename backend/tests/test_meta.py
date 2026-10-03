def test_media_limits(client):
    body = client.get("/api/v1/meta/media-limits").json()
    assert body["max_photo_bytes"] == 10 * 1024 * 1024
    assert body["evidence_retention_days"] == 90
    assert body["min_signup_age"] == 16


def test_las_reglas_del_juego_ya_no_se_publican(client):
    """Se retiraron con el juego (ADR-046)."""
    assert client.get("/api/v1/meta/game-rules").status_code == 404
