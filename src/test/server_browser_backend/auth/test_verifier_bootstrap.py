import base64
import json
import urllib.parse
from unittest.mock import AsyncMock, MagicMock

import betterproto

import pytest

from server_browser_backend.auth import verifier_bootstrap as bootstrap
from server_browser_backend.auth.steam_login import PlayFabSession
from server_browser_backend.auth.steamio_login import SteamRefreshResult
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    write_credentials,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable


@pytest.mark.parametrize("wire", ["json", "protobuf"])
def test_auth_transport_sends_only_protobuf_payload(monkeypatch, wire):
    request = bootstrap._Begin(
        name="verifier",
        platform=1,
        details=bootstrap._Device(name="verifier", platform=1, os_type=-203),
        website="Client",
    )
    response = MagicMock()
    response.headers = {"x-eresult": "1"}
    expected = bootstrap.auth.BeginAuthSessionViaQrResponse(client_id=12, request_id=b"pending")
    response.read.return_value = (
        json.dumps({"response": {"client_id": "12", "request_id": "cGVuZGluZw=="}}).encode()
        if wire == "json" else betterproto.Message.__bytes__(expected)
    )
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value = response
    monkeypatch.setattr(
        bootstrap.urllib.request, "build_opener", lambda *handlers: opener
    )
    result = bootstrap._auth_call("BeginAuthSessionViaQR", request, bootstrap.auth.BeginAuthSessionViaQrResponse())
    assert (result.client_id, result.request_id) == (12, b"pending")
    http = opener.open.call_args.args[0]
    payload = urllib.parse.parse_qs(http.data.decode())
    assert base64.b64decode(
        payload["input_protobuf_encoded"][0]
    ) == betterproto.Message.__bytes__(request)
    assert (
        http.full_url
        == "https://api.steampowered.com/IAuthenticationService/BeginAuthSessionViaQR/v1/"
    )


def test_qr_polling_handles_rotated_challenges(monkeypatch):
    auth = bootstrap.auth
    responses = iter(
        [
            auth.BeginAuthSessionViaQrResponse(
                client_id=12, request_id=b"pending", challenge_url="https://s.team/q/first",
            ),
            auth.PollAuthSessionStatusResponse(
                new_client_id=13, new_challenge_url="https://s.team/q/second",
                refresh_token="incomplete",
            ),
            auth.PollAuthSessionStatusResponse(refresh_token="private-refresh", access_token="private-access"),
        ]
    )
    requests = []
    displayed = []

    def call(request, *, timeout):
        if "PollAuthSessionStatus" in request.full_url:
            data = urllib.parse.parse_qs(request.data)[b"input_protobuf_encoded"][0]
            requests.append(auth.PollAuthSessionStatusRequest().parse(base64.b64decode(data)))
        response = MagicMock()
        response.headers = {"x-eresult": "1"}
        response.read.return_value = betterproto.Message.__bytes__(next(responses))
        response.__enter__.return_value = response
        return response

    opener = MagicMock()
    opener.open.side_effect = call
    monkeypatch.setattr(bootstrap.urllib.request, "build_opener", lambda *handlers: opener)
    monkeypatch.setattr(bootstrap, "_display_qr", displayed.append)
    monkeypatch.setattr(bootstrap.time, "sleep", lambda interval: None)
    assert bootstrap._qr_refresh_token(30) == "private-refresh"
    assert displayed == ["https://s.team/q/first", "https://s.team/q/second"]
    assert [(req.client_id, req.request_id) for req in requests] == [(12, b"pending"), (13, b"pending")]


@pytest.mark.parametrize(
    "phase", ["begin", "display", "poll", "poll-overrun", "cancel", "approved"]
)
@pytest.mark.parametrize("cached", [False, True])
def test_approval_budget_at_http_boundary(tmp_path, monkeypatch, phase, cached):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    monkeypatch.delenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", raising=False)
    if cached:
        write_credentials(
            path,
            {
                "version": 1,
                "steam_refresh_token": "private-existing-refresh",
                "playfab_id": "ABC",
                "playfab_session_ticket": "private-existing-session",
                "updated_at": 1,
            },
        )
    original_files = {item.name: item.read_bytes() for item in tmp_path.iterdir()}
    clock = [0.0]
    monkeypatch.setattr(bootstrap.time, "monotonic", lambda: clock[0])
    timeouts = []

    def open_response(request, *, timeout):
        timeouts.append(timeout)
        if "BeginAuthSessionViaQR" in request.full_url:
            clock[0] = 1 if phase == "begin" else 0.25
            payload = {
                "client_id": "12",
                "request_id": "cGVuZGluZw==",
                "challenge_url": "https://s.team/q/pending",
            }
        else:
            if phase == "cancel":
                raise KeyboardInterrupt()
            clock[0] = {"poll": 1, "poll-overrun": 12}.get(phase, 0.75)
            payload = {
                "refresh_token": "private-refresh",
                "access_token": "private-access",
            }
        response = MagicMock()
        response.headers = {"x-eresult": "1"}
        response.read.return_value = json.dumps({"response": payload}).encode()
        response.__enter__.return_value = response
        return response

    opener = MagicMock()
    opener.open.side_effect = open_response
    monkeypatch.setattr(bootstrap.urllib.request, "build_opener", lambda *args: opener)

    def display(url):
        if phase == "display":
            clock[0] = 1

    monkeypatch.setattr(bootstrap, "_display_qr", display)
    login = AsyncMock(
        return_value=SteamRefreshResult(PlayFabSession("DEF", "private-session"), "private-rotated")
    )
    monkeypatch.setattr(bootstrap, "_login", login)
    if phase == "approved":
        bootstrap.bootstrap(1)
        login.assert_awaited_once_with("private-refresh")
        saved = read_credentials(path)
        assert saved["playfab_id"] == "DEF"
        assert "steam_access_token" not in json.loads(path.read_bytes())
    else:
        error = KeyboardInterrupt if phase == "cancel" else SessionUnavailable
        with pytest.raises(error):
            bootstrap.bootstrap(1)
        login.assert_not_called()
        assert {
            item.name: item.read_bytes() for item in tmp_path.iterdir()
        } == original_files
    assert timeouts == ([1] if phase in {"begin", "display"} else [1, 0.75])


def test_qr_is_rendered_in_terminal(capsys):
    bootstrap._display_qr("https://s.team/q/test-challenge")
    output = capsys.readouterr().out
    assert any(block in output for block in ("█", "▀", "▄"))
    assert "https://s.team/q/test-challenge" not in output


@pytest.mark.parametrize(
    "url", ["http://s.team/q/a", "https://attacker.test/q/a", "https://s.team/q/a\n"]
)
def test_unexpected_qr_urls_are_rejected(url):
    with pytest.raises(SessionUnavailable):
        bootstrap._display_qr(url)


@pytest.mark.parametrize("accepted", [False, True])
@pytest.mark.parametrize("existing", [False, True])
def test_bootstrap_saves_tokens_only_for_expected_account(
    tmp_path, monkeypatch, accepted, existing, capsys
):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", "ABC")
    if existing:
        write_credentials(path, {
            "version": 1, "playfab_id": "123", "steam_refresh_token": "old-refresh",
            "playfab_session_ticket": "old-session",
            "updated_at": 1,
        })
        original = path.read_bytes()
    monkeypatch.setattr(
        bootstrap,
        "_qr_refresh_token",
        lambda timeout: "private-refresh",
    )
    login = AsyncMock(
        return_value=SteamRefreshResult(
            PlayFabSession("ABC" if accepted else "DEF", "private-session"), "private-rotated"
        )
    )
    monkeypatch.setattr(bootstrap, "_login", login)
    if accepted:
        bootstrap.bootstrap(30)
        value = read_credentials(path)
        assert value["playfab_id"] == "ABC"
        assert value["steam_refresh_token"] == "private-rotated"
        assert "steam_access_token" not in json.loads(path.read_bytes())
        assert value["playfab_session_ticket"] == "private-session"
    else:
        with pytest.raises(SessionUnavailable):
            bootstrap.bootstrap(30)
        if existing:
            assert path.read_bytes() == original
        else:
            assert not path.exists()
    login.assert_awaited_once_with("private-refresh")
    assert "private-" not in capsys.readouterr().out


def test_bootstrap_approval_failure_creates_no_file(tmp_path, monkeypatch):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))

    def fail(timeout):
        raise SessionUnavailable()

    monkeypatch.setattr(bootstrap, "_qr_refresh_token", fail)
    login = AsyncMock()
    monkeypatch.setattr(bootstrap, "_login", login)
    with pytest.raises(SessionUnavailable):
        bootstrap.bootstrap(30)
    login.assert_not_called()
    assert not path.exists()


def test_concurrent_first_bootstrap_preserves_first_publication(tmp_path, monkeypatch):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    monkeypatch.delenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", raising=False)
    winner = {
        "version": 1, "playfab_id": "ABC", "steam_refresh_token": "winner-refresh",
        "playfab_session_ticket": "winner-session",
        "updated_at": 1,
    }

    def approve(timeout):
        write_credentials(path, winner)
        return "other-refresh"

    monkeypatch.setattr(bootstrap, "_qr_refresh_token", approve)
    monkeypatch.setattr(bootstrap, "_login", AsyncMock(return_value=SteamRefreshResult(
        PlayFabSession("DEF", "other-session"), "rotated",
    )))
    with pytest.raises(SessionUnavailable):
        bootstrap.bootstrap(30)
    assert read_credentials(path) == winner
