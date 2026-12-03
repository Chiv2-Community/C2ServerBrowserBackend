import asyncio
import json
import os
import time
from unittest.mock import AsyncMock

import pytest

from server_browser_backend.auth import steamio_login
from server_browser_backend.auth.steam_login import PlayFabSession
from server_browser_backend.auth.steamio_login import SteamRefreshResult
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    write_credentials,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable


@pytest.fixture
def saved_session(tmp_path):
    path = tmp_path / "session.json"
    value = {
        "version": 1,
        "steam_refresh_token": "private-refresh",
        "playfab_id": "ABC",
        "playfab_session_ticket": "private-session",
        "updated_at": time.time(),
    }
    write_credentials(path, value)
    return path, value


def test_private_atomic_session_storage(saved_session):
    path, value = saved_session
    assert path.stat().st_mode & 0o777 == 0o600
    assert read_credentials(path) == value
    write_credentials(path, {**value, "playfab_session_ticket": "replacement"})
    assert read_credentials(path)["playfab_session_ticket"] == "replacement"
    assert list(path.parent.glob(".verifier-session-*")) == []


def test_first_publication_cannot_be_clobbered(saved_session, monkeypatch):
    saved, winner = saved_session
    path = saved.with_name("new-session")
    fsync = os.fsync

    def publish_competitor(fd):
        fsync(fd)
        # Both writers started with no destination. Publish the competitor after
        # this writer finished its private inode but before it publishes.
        monkeypatch.setattr(os, "fsync", fsync)
        write_credentials(path, winner)

    monkeypatch.setattr(os, "fsync", publish_competitor)
    with pytest.raises(SessionUnavailable):
        write_credentials(path, {**winner, "playfab_id": "DEF"})
    assert read_credentials(path) == winner
    assert not list(path.parent.glob(".verifier-session-*"))


def test_oversized_encoded_update_preserves_saved_session(saved_session):
    path, value = saved_session
    with pytest.raises(SessionUnavailable):
        write_credentials(path, {**value, "padding": "x" * 65536})
    assert read_credentials(path) == value


@pytest.mark.parametrize("mode", [0o644, 0o660])
def test_shared_session_files_are_rejected(saved_session, mode):
    path, _ = saved_session
    path.chmod(mode)
    with pytest.raises(SessionUnavailable):
        read_credentials(path)


def test_symlinks_are_not_read_or_replaced(saved_session):
    path, value = saved_session
    link = path.parent / "link"
    link.symlink_to(path)
    for action in (
        lambda: read_credentials(link),
        lambda: write_credentials(link, value),
    ):
        with pytest.raises(SessionUnavailable):
            action()
    assert link.is_symlink()
    assert read_credentials(path) == value


@pytest.mark.parametrize(
    "patch",
    [
        {"version": 2},
        {"version": True},
        {"version": 1.0},
        {"steam_refresh_token": ""},
        {"steam_access_token": "has whitespace"},
        {"playfab_session_ticket": ""},
        {"playfab_id": "not-an-id"},
        {"updated_at": float("nan")},
        {"updated_at": True},
        {"updated_at": 10**400},
    ],
)
def test_invalid_session_contents_are_rejected(saved_session, patch):
    path, value = saved_session
    path.write_text(json.dumps({**value, **patch}))
    with pytest.raises(SessionUnavailable):
        read_credentials(path)


@pytest.mark.parametrize("success", [True, False])
def test_renewal_preserves_account_and_updates_saved_tokens(
    saved_session, monkeypatch, success
):
    path, value = saved_session
    legacy = {**value, "steam_access_token": "private-legacy-access"}
    path.write_text(json.dumps(legacy))
    monkeypatch.setattr(
        steamio_login,
        "_login",
        AsyncMock(
            return_value=SteamRefreshResult(
                PlayFabSession("ABC" if success else "DEF", "replacement"), "rotated-refresh"
            )
        ),
    )
    if success:
        asyncio.run(steamio_login._stored_login(path, "ABC"))
        updated = read_credentials(path)
        assert updated["steam_refresh_token"] == "rotated-refresh"
        assert updated["playfab_session_ticket"] == "replacement"
        assert "steam_access_token" not in json.loads(path.read_bytes())
    else:
        with pytest.raises(SessionUnavailable):
            asyncio.run(steamio_login._stored_login(path, "ABC"))
        assert read_credentials(path) == legacy


@pytest.fixture
def startup_environment(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith("GAME_JOIN_") or key == "STEAM_SESSION_FILE":
            monkeypatch.delenv(key)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_KEY", "test-admin")
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")


def test_worker_rejects_switched_account_before_using_refresh_token(saved_session, monkeypatch):
    path, _ = saved_session
    before = path.read_bytes()
    login = AsyncMock()
    monkeypatch.setattr(steamio_login, "_login", login)
    with pytest.raises(SessionUnavailable):
        asyncio.run(steamio_login._stored_login(path, "DEF"))
    login.assert_not_called()
    assert path.read_bytes() == before


def test_stale_renewal_cannot_revert_account_switch(saved_session, monkeypatch):
    path, original = saved_session
    switched = {**original, "playfab_id": "DEF", "steam_refresh_token": "new-refresh",
                "playfab_session_ticket": "new-session"}

    async def login(token):
        assert token == original["steam_refresh_token"]
        write_credentials(path, switched)
        return SteamRefreshResult(PlayFabSession(original["playfab_id"], "late-session"), "late-token")

    monkeypatch.setattr(steamio_login, "_login", login)
    with pytest.raises(SessionUnavailable):
        asyncio.run(steamio_login._stored_login(path, "ABC"))
    assert read_credentials(path) == switched


def test_default_startup_requires_a_session(startup_environment):
    from server_browser_backend.main import create_default_app, create_unvalidated_app

    with pytest.raises(ValueError):
        create_default_app()
    assert create_unvalidated_app().browser_api.game_join is None


def test_default_startup_reuses_saved_session(
    startup_environment, saved_session, monkeypatch
):
    from server_browser_backend.main import create_default_app

    path, value = saved_session
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    login = AsyncMock()
    monkeypatch.setattr(steamio_login, "_login", login)
    application = create_default_app()
    managed = application.browser_api.game_join.verifier._session_ticket
    assert managed.ticket() == value["playfab_session_ticket"]
    login.assert_not_called()


def test_default_startup_rejects_invalid_or_mismatched_session(
    startup_environment, saved_session, monkeypatch
):
    from server_browser_backend.main import create_default_app

    path, _ = saved_session
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", "DEF")
    with pytest.raises(ValueError):
        create_default_app()
    monkeypatch.delenv("GAME_JOIN_VERIFIER_PLAYFAB_ID")
    path.chmod(0o644)
    with pytest.raises(ValueError):
        create_default_app()
