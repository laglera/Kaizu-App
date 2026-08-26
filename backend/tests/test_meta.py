from app.core import game


def test_game_rules_exposes_balance(client):
    body = client.get("/api/v1/meta/game-rules").json()
    assert body["hp_max"] == game.HP_MAX
    assert body["damage_full_fail_day"] == 20
    assert body["heal_full_success_day"] == 10
    # La asimetría 2:1 es la decisión de balance de DECISIONS.md §2.1, no un detalle
    assert body["damage_full_fail_day"] == 2 * body["heal_full_success_day"]


def test_leagues_cover_every_level_without_gaps():
    levels = [lvl for _, a, b in game.LEAGUES for lvl in range(a, b + 1)]
    assert levels == list(range(1, game.MAX_LEVEL + 1))


def test_media_limits(client):
    body = client.get("/api/v1/meta/media-limits").json()
    assert body["max_photo_bytes"] == 10 * 1024 * 1024
    assert body["evidence_retention_days"] == 90
    assert body["min_signup_age"] == 16
