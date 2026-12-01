"""Admission signing identity belongs to one backend process/service graph."""

from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from server_browser_backend.auth.signing import SigningKeys


def test_process_keys_are_fresh_and_do_not_need_a_keyring():
    first, second = SigningKeys(), SigningKeys()
    first_jwk = first.get_jwks_response().keys[0]
    second_jwk = second.get_jwks_response().keys[0]
    assert first.path is second.path is None
    assert first_jwk.kid != second_jwk.kid
    assert first_jwk.n != second_jwk.n
    token, _ = first.issue_game_admission(
        issuer="https://browser.example", server_id=str(uuid4()), playfab_id="ABC"
    )
    public = jwt.PyJWK.from_dict(first_jwk.model_dump(by_alias=True)).key
    assert (
        jwt.decode(token, public, algorithms=["RS256"], options={"verify_aud": False})[
            "sub"
        ]
        == "ABC"
    )
    other = jwt.PyJWK.from_dict(second_jwk.model_dump(by_alias=True)).key
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, other, algorithms=["RS256"], options={"verify_aud": False})


def test_service_restart_publishes_new_keys_and_new_registrations(
    monkeypatch, tmp_path
):
    from server_browser_backend.main import create_default_app

    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_KEY", "restart-test-admin")
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "")
    for name in (
        "GAME_JOIN_AUDIENCE",
        "GAME_JOIN_VERIFIER_SESSION_TICKET",
        "DISCORD_SIGNING_KEYRING",
    ):
        monkeypatch.delenv(name, raising=False)
    request = {
        "name": "restart test",
        "description": "",
        "current_map": "Test",
        "player_count": 0,
        "max_players": 32,
        "ports": {"game": 7777, "ping": 7778, "a2s": 7779},
    }
    with TestClient(create_default_app(), client=("127.0.0.1", 50000)) as first:
        one = first.get("/api/v1/game-join-jwks.json")
        registration = first.post("/api/v1/servers", json=request).json()
        assert one.headers["cache-control"] == "no-store"
    with TestClient(create_default_app(), client=("127.0.0.1", 50000)) as second:
        two = second.get("/api/v1/game-join-jwks.json")
        assert second.get("/api/v1/servers").json() == {"servers": []}
        fresh = second.post("/api/v1/servers", json=request).json()
    assert one.json()["keys"][0]["kid"] != two.json()["keys"][0]["kid"]
    assert one.json()["keys"][0]["n"] != two.json()["keys"][0]["n"]
    assert registration["server"]["unique_id"] != fresh["server"]["unique_id"]
    assert not any("signing" in path.name for path in tmp_path.iterdir())


def test_verifier_configuration_requires_both_values(monkeypatch, tmp_path):
    from server_browser_backend.main import create_default_app

    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_KEY", "restart-test-admin")
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    monkeypatch.delenv("GAME_JOIN_VERIFIER_SESSION_TICKET", raising=False)
    with pytest.raises(ValueError, match="requires both"):
        create_default_app()
