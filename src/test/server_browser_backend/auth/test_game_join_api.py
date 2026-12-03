import hashlib
from dataclasses import replace
from datetime import datetime
from ipaddress import ip_address
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from server_browser_backend.auth.game_identity import (
    GameIdentityUnavailable,
    InvalidGameCredential,
    PlayFabIdentityVerifier,
    VerifiedGameIdentity,
)
from server_browser_backend.auth.game_join import GameJoinService
from server_browser_backend.auth.signing import SigningKeys


@pytest.fixture
def joining(app, browser, tmp_path):
    verifier = Mock(spec=PlayFabIdentityVerifier)
    verifier.verify.return_value = VerifiedGameIdentity("ABC123")
    signing = SigningKeys()
    browser.game_join = GameJoinService(
        browser.server_list,
        verifier,
        "https://browser.example",
        signing=signing,
    )
    browser.game_signing_keys = signing
    with TestClient(app, client=("198.51.100.1", 12345)) as client:
        registration = client.post(
            "/api/v1/servers",
            json={
                "ports": {"game": 7777, "a2s": 7778, "ping": 7779},
                "name": "test",
                "description": "",
                "current_map": "map",
                "player_count": 0,
                "max_players": 32,
            },
        ).json()
        server_id = registration["server"]["unique_id"]
        yield client, browser.game_join, verifier, server_id, registration["key"]


SECRET = "s" * 43


def test_offline_admission_without_verifier(monkeypatch, tmp_path):
    from server_browser_backend import main

    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    monkeypatch.setattr(main, "_configured_verifier_session", lambda: pytest.fail("verifier requested"))
    with TestClient(main.create_offline_admission_app(), client=("198.51.100.1",12345)) as client:
        registered = client.post("/api/v1/servers", json={
            "ports":{"game":7777,"a2s":7778,"ping":7779},"name":"offline","description":"",
            "current_map":"test","player_count":0,"max_players":32,
        })
        assert registered.is_success
        challenge = begin(client)
        assert challenge.headers["X-PlayFab-Validation"] == "disabled"
        grant = admission(client, challenge.json()["challenge_id"])
        assert grant.is_success and grant.json()["ticket"]
        assert not admission(client, challenge.json()["challenge_id"]).is_success
        missing = client.get("/absent")
        assert missing.status_code == 404 and missing.headers["X-PlayFab-Validation"] == "disabled"


@pytest.mark.parametrize("factory,kwargs,policy,challenge_status", [
    ("create_default_app", {}, "enabled", 200),
    ("create_default_app", {"no_playfab_verify": True}, "disabled", 200),
    ("create_default_app", {"no_playfab_validation": True}, "disabled", 503),
    ("create_offline_admission_app", {}, "disabled", 200),
    ("create_unvalidated_app", {}, "disabled", 503),
])
def test_worker_modes_preserve_admission_behavior(
    monkeypatch, tmp_path, factory, kwargs, policy, challenge_status,
):
    import os
    from server_browser_backend import main

    for key in tuple(os.environ):
        if key.startswith("GAME_JOIN_VERIFIER_") or key == "STEAM_SESSION_FILE":
            monkeypatch.delenv(key)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    monkeypatch.setenv("GAME_JOIN_VERIFIER_SESSION_TICKET", "test-session")
    with TestClient(getattr(main, factory)(**kwargs), client=("198.51.100.1", 12345)) as client:
        registered = client.post("/api/v1/servers", json={
            "ports": {"game": 7777, "a2s": 7778, "ping": 7779},
            "name": "mode-test", "description": "", "current_map": "test",
            "player_count": 0, "max_players": 32,
        })
        assert registered.is_success
        challenge = begin(client)
        assert challenge.status_code == challenge_status
        assert challenge.headers["X-PlayFab-Validation"] == policy


def test_factory_rejects_conflicting_mode_keywords():
    from server_browser_backend.main import create_default_app

    with pytest.raises(ValueError, match="Conflicting admission modes"):
        create_default_app(no_playfab_verify=True, no_playfab_validation=True)


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/v1/game-join-jwks.json"),
        ("POST", "/api/v1/game-admissions"),
        ("POST", "/api/v1/game-join-challenges"),
    ],
)
def test_old_auth_routes_are_removed(app, method, path):
    with TestClient(app) as client:
        assert client.request(method, path).status_code == 404


def test_jwks_is_public_even_for_banned_sources(joining, browser, admin_key):
    client, _, _, _, _ = joining
    browser.ban_list.add_all(admin_key, ["198.51.100.1"])
    response = client.get("/api/v1/auth/jwks.json")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert len(response.json()["keys"]) == 1
    assert client.get("/api/v1/servers").status_code == 403


@pytest.fixture
def signed_joining(joining, browser, tmp_path):
    return joining


def admission(client, challenge):
    return client.post(
        "/api/v1/auth/token",
        json={
            "challenge_id": challenge,
            "secret": SECRET,
        },
    )


def test_signed_admission_contains_only_verified_claims(signed_joining, caplog):
    import time

    import jwt

    client, service, verifier, server, key = signed_joining
    challenge = begin(client).json()["challenge_id"]
    response = admission(client, challenge)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    token = response.json()["ticket"]
    header = jwt.get_unverified_header(token)
    jwks = client.get("/api/v1/auth/jwks.json")
    assert jwks.headers["cache-control"] == "no-store"
    public = next(
        key
        for key in jwt.PyJWKSet.from_dict(jwks.json()).keys
        if key.key_id == header["kid"]
    )
    claims = jwt.decode(
        token,
        public.key,
        algorithms=["RS256"],
        issuer="https://browser.example",
        audience=f"urn:unchained:server:{server}",
    )
    assert header["typ"] == "unchained-game-join+jwt"
    assert claims["purpose"] == "unchained.game-join" and claims["version"] == 2
    assert claims["sub"] == "ABC123"
    assert set(claims) == {
        "iss",
        "sub",
        "aud",
        "purpose",
        "version",
        "iat",
        "nbf",
        "exp",
        "jti",
    }
    assert claims["iat"] == claims["nbf"]
    assert 0 < claims["exp"] - claims["iat"] <= 60
    assert response.json()["expires_at"] == claims["exp"]
    assert claims["exp"] > int(time.time())
    assert admission(client, challenge).status_code == 401
    assert token not in caplog.text and "synthetic-proof" not in caplog.text
    verifier.verify.assert_called_once()


@pytest.mark.parametrize(
    "failure,expected", [(InvalidGameCredential, 401), (GameIdentityUnavailable, 503)]
)
def test_signed_admission_rejects_invalid_playfab_proof(
    signed_joining, failure, expected
):
    client, service, verifier, _, _ = signed_joining
    verifier.verify.side_effect = failure()
    challenge = begin(client).json()["challenge_id"]
    assert admission(client, challenge).status_code == expected


def test_signed_admission_rechecks_registration_after_provider_io(signed_joining):
    client, service, verifier, server, key = signed_joining
    challenge = begin(client).json()["challenge_id"]
    verifier.verify.side_effect = lambda *_: (
        service.registry.delete(server, key),
        VerifiedGameIdentity("ABC123"),
    )[1]
    assert admission(client, challenge).status_code == 404


def test_signed_admission_needs_no_provider_proof_or_account_database(
    signed_joining, tmp_path
):
    client, service, verifier, _, _ = signed_joining
    for _ in range(2):
        assert (
            admission(client, begin(client).json()["challenge_id"]).status_code == 200
        )
    assert not hasattr(service, "accounts") and not hasattr(service, "eos")
    assert not list(tmp_path.glob("accounts*"))
    assert verifier.verify.call_count == 2


@pytest.mark.parametrize(
    "extra",
    [
        {"eos_id_token": "obsolete"},
        {"playfab_session": "secret"},
        {"platform_id": "untrusted"},
    ],
)
def test_admission_rejects_obsolete_or_credential_fields(signed_joining, extra):
    client, _, verifier, _, _ = signed_joining
    challenge = begin(client).json()["challenge_id"]
    response = client.post(
        "/api/v1/auth/token",
        json={"challenge_id": challenge, "secret": SECRET, **extra},
    )
    assert response.status_code == 400
    verifier.verify.assert_not_called()


def begin(client, **changes):
    return client.post(
        "/api/v1/auth/challenge",
        json={
            "playfab_id": "ABC123",
            "commitment": hashlib.sha256(SECRET.encode()).hexdigest(),
            "audience": "https://browser.example",
            "target_ip": "198.51.100.1",
            "target_port": 7777,
            **changes,
        },
    )


def issue(client, **changes):
    challenge = begin(client, **changes)
    if challenge.status_code != 200:
        return challenge
    return client.post(
        "/api/v1/auth/token",
        json={"challenge_id": challenge.json()["challenge_id"], "secret": SECRET},
    )


def test_challenge_is_single_use_and_jwt_is_not_retained(joining, caplog):
    client, service, verifier, server_id, key = joining
    grant = issue(client)
    assert grant.status_code == 200
    assert grant.headers["cache-control"] == "no-store"
    assert grant.json()["server_id"] == server_id
    assert "secret" not in caplog.text
    assert verifier.verify.call_args.args[0] == "ABC123"
    assert verifier.verify.call_args.args[1].startswith("uc-proof-v1:")
    ticket = grant.json()["ticket"]
    assert service._challenges == {}
    assert not hasattr(service, "tickets")
    assert ticket not in caplog.text


@pytest.mark.parametrize(
    "failure, expected", [(InvalidGameCredential, 401), (GameIdentityUnavailable, 503)]
)
def test_verification_fails_closed(joining, failure, expected):
    client, service, verifier, server_id, key = joining
    verifier.verify.side_effect = failure()
    assert issue(client).status_code == expected


def test_unknown_and_ambiguous_targets_skip_verification(joining):
    client, service, verifier, server_id, key = joining
    assert issue(client, target_port=7776).status_code == 404
    original = service.registry.get(server_id)
    service.registry.register(replace(original, unique_id="duplicate"))
    assert issue(client).status_code == 404
    verifier.verify.assert_not_called()


@pytest.mark.parametrize("change", ["expired", "deleted", "generation", "source"])
def test_invalidated_registration_or_ticket(joining, change):
    client, service, verifier, server_id, key = joining
    challenge = begin(client).json()["challenge_id"]
    if change == "expired":
        service.registry.update(
            server_id, key, lambda server: replace(server, last_heartbeat=0)
        )
    elif change == "deleted":
        service.registry.delete(server_id, key)
    elif change == "generation":
        server = service.registry.delete(server_id, key)
        key = service.registry.register(server)
    elif change == "source":
        service.registry.update(
            server_id,
            key,
            lambda server: replace(server, ip_address=ip_address("198.51.100.2")),
        )
    assert admission(client, challenge).status_code == 404


def test_bounded_verification_budget(joining):
    client, service, verifier, server_id, key = joining
    verifier.verify.side_effect = InvalidGameCredential()
    challenge = begin(client).json()["challenge_id"]
    for _ in range(12):
        assert (
            client.post(
                "/api/v1/auth/token",
                json={"challenge_id": challenge, "secret": SECRET},
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/v1/auth/token",
            json={"challenge_id": challenge, "secret": SECRET},
        ).status_code
        == 429
    )
    assert verifier.verify.call_count == 12


def test_public_commitment_is_not_a_completion_secret(joining):
    client, service, verifier, _, _ = joining
    challenge = begin(client).json()
    response = client.post(
        "/api/v1/auth/token",
        json={"challenge_id": challenge["challenge_id"], "secret": "a" * 43},
    )
    assert response.status_code == 401
    verifier.verify.assert_not_called()
    assert "proof" not in challenge and "secret" not in challenge


def test_challenge_completion_replay_is_rejected(joining):
    client, _, verifier, _, _ = joining
    challenge = begin(client).json()["challenge_id"]
    body = {"challenge_id": challenge, "secret": SECRET}
    assert client.post("/api/v1/auth/token", json=body).status_code == 200
    assert client.post("/api/v1/auth/token", json=body).status_code == 401
    assert verifier.verify.call_count == 1


def test_audience_and_legacy_bearer_requests_are_rejected(joining):
    client, _, verifier, _, _ = joining
    assert begin(client, audience="https://other.example").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/token",
            json={
                "credential": "player-bearer",
                "target_ip": "198.51.100.1",
                "target_port": 7777,
            },
        ).status_code
        == 400
    )
    verifier.verify.assert_not_called()


def test_completion_rejects_extra_player_credential_field(joining):
    client, _, verifier, _, _ = joining
    challenge = begin(client).json()["challenge_id"]
    assert (
        client.post(
            "/api/v1/auth/token",
            json={
                "challenge_id": challenge,
                "secret": SECRET,
                "credential": "synthetic-not-a-session",
            },
        ).status_code
        == 400
    )
    verifier.verify.assert_not_called()


def test_public_proof_matches_rust_vector():
    from server_browser_backend.auth.game_join import account_proof

    assert (
        account_proof(
            "https://browser.example", "server-1", "ABC123", "c" * 43, "d" * 64
        )
        == "uc-proof-v1:6205faeb8b646982ebe2fbc7aaa3c6e34d7ed72f03222965824407f5342557d8"
    )


@pytest.mark.parametrize(
    "mutation", ["expiry", "source", "generation", "identity", "expiry_during_read"]
)
def test_challenge_binding_survives_network_io(joining, mutation):
    client, service, verifier, server, key = joining
    challenge = begin(client).json()["challenge_id"]
    if mutation == "expiry":
        service.clock = lambda: datetime.now().timestamp() + 120
    elif mutation == "source":
        from server_browser_backend.auth.game_identity import InvalidGameCredential

        with pytest.raises(InvalidGameCredential):
            service.issue_admission("198.51.100.2", challenge, SECRET)
        verifier.verify.assert_not_called()
        return
    elif mutation == "generation":
        current = service.registry.delete(server, key)
        service.registry.register(current)
    elif mutation == "identity":
        verifier.verify.return_value = VerifiedGameIdentity("DEF")
    else:

        def expire(*_):
            service.clock = lambda: datetime.now().timestamp() + 120
            return VerifiedGameIdentity("ABC123")

        verifier.verify.side_effect = expire
    assert client.post(
        "/api/v1/auth/token", json={"challenge_id": challenge, "secret": SECRET}
    ).status_code in (401, 404)


def test_pending_challenges_are_bounded_per_source_not_claimed_account(joining):
    client, _, verifier, _, _ = joining
    for _ in range(12):
        assert begin(client).status_code == 200
    assert begin(client).status_code == 429
    verifier.verify.assert_not_called()


def test_claimed_account_cannot_reserve_victims_challenge_budget(joining):
    client, service, _, _, _ = joining
    for _ in range(4):
        assert begin(client).status_code == 200
    assert (
        service.begin(
            "198.51.100.2",
            ip_address("198.51.100.1"),
            7777,
            "ABC123",
            hashlib.sha256(SECRET.encode()).hexdigest(),
            "https://browser.example",
        ).playfab_id
        == "ABC123"
    )


def test_concurrent_completion_mints_one_grant(joining):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    client, service, verifier, _, _ = joining
    challenge = begin(client).json()["challenge_id"]
    barrier = threading.Barrier(2)

    def verify(*_):
        barrier.wait(timeout=5)
        return VerifiedGameIdentity("ABC123")

    verifier.verify.side_effect = verify

    def complete():
        try:
            service.issue_admission("198.51.100.1", challenge, SECRET)
            return True
        except InvalidGameCredential:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: complete(), range(2))) == [False, True]
