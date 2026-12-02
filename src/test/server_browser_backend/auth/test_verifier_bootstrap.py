import base64
import json
import urllib.parse
from unittest.mock import AsyncMock, MagicMock

import betterproto

import pytest

from server_browser_backend.auth import verifier_bootstrap as bootstrap
from server_browser_backend.auth.verifier_credentials import read_credentials
from server_browser_backend.auth.verifier_session import SessionUnavailable


def test_auth_transport_sends_only_protobuf_payload(monkeypatch):
    request = bootstrap._Begin(
        name="verifier",
        platform=1,
        details=bootstrap._Device(name="verifier", platform=1, os_type=-203),
        website="Client",
    )
    response = MagicMock()
    response.headers = {"x-eresult": "1"}
    response.read.return_value = json.dumps({"response": {"client_id": "12"}}).encode()
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value = response
    monkeypatch.setattr(
        bootstrap.urllib.request, "build_opener", lambda *handlers: opener
    )
    assert bootstrap._auth_call("BeginAuthSessionViaQR", request) == {"client_id": "12"}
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
    responses = iter(
        [
            {
                "client_id": "12",
                "request_id": base64.b64encode(b"pending").decode(),
                "challenge_url": "https://s.team/q/first",
                "interval": 1,
            },
            {"new_client_id": "13", "new_challenge_url": "https://s.team/q/second"},
            {"refresh_token": "private-refresh", "access_token": "private-access"},
        ]
    )
    requests = []
    displayed = []

    def call(method, request):
        requests.append((method, request))
        return next(responses)

    monkeypatch.setattr(bootstrap, "_auth_call", call)
    monkeypatch.setattr(bootstrap, "_display_qr", displayed.append)
    monkeypatch.setattr(bootstrap.time, "sleep", lambda interval: None)
    result = bootstrap._qr_tokens(30)
    assert result["refresh_token"] == "private-refresh"
    assert displayed == ["https://s.team/q/first", "https://s.team/q/second"]
    assert requests[1][1].client_id == 12
    assert requests[2][1].client_id == 13
    assert requests[2][1].request_id == b"pending"


def test_qr_approval_deadline(monkeypatch):
    monkeypatch.setattr(
        bootstrap,
        "_auth_call",
        lambda *args: {
            "client_id": "12",
            "request_id": "cGVuZGluZw==",
            "challenge_url": "https://s.team/q/pending",
        },
    )
    monkeypatch.setattr(bootstrap, "_display_qr", lambda url: None)
    clock = iter([0, 100])
    monkeypatch.setattr(bootstrap.time, "monotonic", lambda: next(clock))
    with pytest.raises(SessionUnavailable):
        bootstrap._qr_tokens(1)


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
def test_bootstrap_saves_tokens_only_for_expected_account(
    tmp_path, monkeypatch, accepted, capsys
):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", "ABC")
    monkeypatch.setattr(
        bootstrap,
        "_qr_tokens",
        lambda timeout: {
            "refresh_token": "private-refresh",
            "access_token": "private-access",
        },
    )
    login = AsyncMock(
        return_value={
            "PlayFabId": "ABC" if accepted else "DEF",
            "SessionTicket": "private-session",
            "SteamRefreshToken": "private-rotated",
        }
    )
    monkeypatch.setattr(bootstrap, "_login", login)
    if accepted:
        bootstrap.bootstrap(30)
        value = read_credentials(path)
        assert value["steam_refresh_token"] == "private-rotated"
        assert value["steam_access_token"] == "private-access"
        assert value["playfab_session_ticket"] == "private-session"
    else:
        with pytest.raises(SessionUnavailable):
            bootstrap.bootstrap(30)
        assert not path.exists()
    login.assert_awaited_once_with("private-refresh")
    assert "private-" not in capsys.readouterr().out


def test_bootstrap_approval_failure_creates_no_file(tmp_path, monkeypatch):
    path = tmp_path / "session.json"
    monkeypatch.setenv("STEAM_SESSION_FILE", str(path))

    def fail(timeout):
        raise SessionUnavailable()

    monkeypatch.setattr(bootstrap, "_qr_tokens", fail)
    login = AsyncMock()
    monkeypatch.setattr(bootstrap, "_login", login)
    with pytest.raises(SessionUnavailable):
        bootstrap.bootstrap(30)
    login.assert_not_called()
    assert not path.exists()
