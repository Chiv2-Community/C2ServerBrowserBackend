"""Backend-owned sessions renew without accepting joining-player credentials."""

import io
import json
import subprocess
import threading
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from server_browser_backend.auth.game_identity import (
    GameIdentityUnavailable,
    PlayFabIdentityVerifier,
)
from server_browser_backend.auth.steam_login import SteamSessionLogin
from server_browser_backend.auth.verifier_session import (
    ManagedVerifierSession,
    SessionUnavailable,
)


class Response(io.BytesIO):
    status = 200


def response():
    return Response(json.dumps({"code": 200, "data": {"Data": {}}}).encode())


def failure(code=1074, name="NotAuthenticated", status=401):
    return urllib.error.HTTPError(
        "https://EBF8D.playfabapi.com/Client/GetUserData",
        status,
        "sensitive-message",
        {},
        io.BytesIO(json.dumps({"errorCode": code, "error": name}).encode()),
    )


def managed(acquire=None):
    clock = [0.0]
    acquire = acquire or Mock(side_effect=["old-session", "new-session"])
    session = ManagedVerifierSession(
        acquire, refresh_seconds=60, retry_seconds=30, clock=lambda: clock[0]
    )
    return session, acquire, clock


def test_login_is_lazy_cached_and_refreshed_at_the_next_use():
    session, acquire, clock = managed()
    acquire.assert_not_called()
    assert session.ticket() == session.ticket() == "old-session"
    assert acquire.call_count == 1
    clock[0] = 59
    assert session.ticket() == "old-session"
    clock[0] = 60
    assert session.ticket() == "new-session"
    assert acquire.call_count == 2


def test_concurrent_requests_share_one_login():
    entered = threading.Event()
    release = threading.Event()

    def login():
        entered.set()
        assert release.wait(5)
        return "shared-session"

    acquire = Mock(side_effect=login)
    session, _, _ = managed(acquire)
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(session.ticket) for _ in range(8)]
        assert entered.wait(5)
        release.set()
        assert [future.result() for future in futures] == ["shared-session"] * 8
    acquire.assert_called_once()


def test_refresh_failure_retains_old_ticket_and_backs_off():
    acquire = Mock(side_effect=["old", OSError("private-token"), "new"])
    session, _, clock = managed(acquire)
    assert session.ticket() == "old"
    clock[0] = 60
    assert session.ticket() == "old"
    clock[0] = 89
    assert session.ticket() == "old"
    assert acquire.call_count == 2
    clock[0] = 90
    assert session.ticket() == "new"


def test_failed_initial_login_is_cooled_down_and_redacted():
    acquire = Mock(side_effect=OSError("private-token"))
    session, _, clock = managed(acquire)
    for _ in range(3):
        with pytest.raises(SessionUnavailable) as error:
            session.ticket()
        assert "private-token" not in str(error.value)
    acquire.assert_called_once()
    clock[0] = 30
    with pytest.raises(SessionUnavailable):
        session.ticket()
    assert acquire.call_count == 2


@pytest.mark.parametrize("ticket", ["", "a\nb", "a" * 8193, None, 42])
def test_invalid_login_output_is_not_cached(ticket):
    session, _, _ = managed(Mock(return_value=ticket))
    with pytest.raises(SessionUnavailable):
        session.ticket()


def test_late_rejection_does_not_discard_new_session():
    session, acquire, clock = managed()
    old = session.ticket()
    clock[0] = 60
    assert session.ticket() == "new-session"
    session.invalidate(old)
    assert session.ticket() == "new-session"
    assert acquire.call_count == 2


@pytest.mark.parametrize(
    "code,name",
    [
        (1074, "NotAuthenticated"),
        (1100, "InvalidSessionTicket"),
    ],
)
def test_explicit_session_rejection_relogs_and_retries_read_once(code, name):
    session, acquire, _ = managed()
    verifier = PlayFabIdentityVerifier(session)
    verifier._opener = Mock()
    verifier._opener.open.side_effect = [failure(code, name), response()]
    assert verifier._call("GetUserData", {"Keys": ["UnchainedJoin_v1"]}) == {"Data": {}}
    requests = [call.args[0] for call in verifier._opener.open.call_args_list]
    assert [request.get_header("X-authorization") for request in requests] == [
        "old-session",
        "new-session",
    ]
    assert acquire.call_count == 2


def test_repeated_session_rejection_fails_closed_and_cools_down():
    session, acquire, _ = managed()
    verifier = PlayFabIdentityVerifier(session)
    verifier._opener = Mock()
    verifier._opener.open.side_effect = [failure(), failure()]
    with pytest.raises(GameIdentityUnavailable):
        verifier._call("GetUserData", {})
    with pytest.raises(GameIdentityUnavailable):
        verifier._call("GetUserData", {})
    assert verifier._opener.open.call_count == acquire.call_count == 2
    assert session._ticket is None


@pytest.mark.parametrize(
    "error",
    [
        failure(1191, "NotAuthorizedByTitle", 403),
        failure(1199, "APIClientRequestRateLimitExceeded", 429),
        failure(1123, "ServiceUnavailable", 500),
        failure(1101, "UnableToConnectToDatabase", 500),
        failure(1002, "AccountBanned", 403),
        failure(1074, "NotAuthenticated", 500),
        TimeoutError("private-token"),
    ],
)
def test_outages_and_title_policy_do_not_trigger_relogin(error):
    session, acquire, _ = managed()
    verifier = PlayFabIdentityVerifier(session)
    verifier._opener = Mock()
    verifier._opener.open.side_effect = error
    with pytest.raises(GameIdentityUnavailable):
        verifier._call("GetUserData", {})
    acquire.assert_called_once()
    verifier._opener.open.assert_called_once()


def test_expired_ticket_is_not_reused_when_relogin_fails():
    session, acquire, _ = managed(Mock(side_effect=["old", OSError("private-token")]))
    verifier = PlayFabIdentityVerifier(session)
    verifier._opener = Mock()
    verifier._opener.open.side_effect = failure()
    with pytest.raises(GameIdentityUnavailable):
        verifier._call("GetUserData", {})
    assert session._ticket is None
    verifier._opener.open.assert_called_once()
    assert acquire.call_count == 2


def test_steam_child_is_bounded_pins_account_and_never_uses_shell(
    tmp_path, monkeypatch
):
    library = tmp_path / "libsteam_api.so"
    library.touch()
    output = (
        b'Steam initialization\n{"SessionTicket":"private-ticket","PlayFabId":"ABC"}\n'
    )
    run = Mock(return_value=subprocess.CompletedProcess([], 0, output))
    monkeypatch.setattr(subprocess, "run", run)
    login = SteamSessionLogin(library, "abc")
    assert login() == "private-ticket"
    arguments = run.call_args
    assert arguments.kwargs["timeout"] == 30
    assert arguments.kwargs["stderr"] is subprocess.DEVNULL
    assert not arguments.kwargs.get("shell")
    assert "private-ticket" not in repr(arguments)
    assert "private-ticket" not in repr(login)


@pytest.mark.parametrize(
    "output",
    [
        b'{"SessionTicket":"private-ticket","PlayFabId":"DEF"}',
        b'{"SessionTicket":"","PlayFabId":"ABC"}',
        b'{"SessionTicket":42,"PlayFabId":"ABC"}',
        b"malformed-private-ticket",
        b"[]",
        b"",
        b"x" * 65537,
    ],
)
def test_steam_child_output_is_validated_and_redacted(tmp_path, monkeypatch, output):
    library = tmp_path / "libsteam_api.so"
    library.touch()
    monkeypatch.setattr(
        subprocess, "run", Mock(return_value=subprocess.CompletedProcess([], 0, output))
    )
    with pytest.raises(SessionUnavailable) as error:
        SteamSessionLogin(library, "ABC")()
    assert "private-ticket" not in str(error.value)


def test_steam_child_failure_is_redacted(tmp_path, monkeypatch):
    library = tmp_path / "libsteam_api.so"
    library.touch()
    monkeypatch.setattr(
        subprocess,
        "run",
        Mock(side_effect=subprocess.TimeoutExpired("private-ticket", 30)),
    )
    with pytest.raises(SessionUnavailable) as error:
        SteamSessionLogin(library, "ABC")()
    assert "private-ticket" not in str(error.value)


def test_native_callback_timeout_cancels_ticket_and_shuts_down(monkeypatch):
    from server_browser_backend.auth import steam_login

    api = Mock()
    api.SteamAPI_InitFlat.return_value = 0
    api.SteamAPI_SteamUser_v023.return_value = 123
    api.SteamAPI_ISteamUser_BLoggedOn.return_value = True
    api.SteamAPI_GetHSteamPipe.return_value = 1
    api.SteamAPI_ISteamUser_GetAuthTicketForWebApi.return_value = 456
    monkeypatch.setattr(steam_login.ctypes, "CDLL", Mock(return_value=api))
    monkeypatch.setattr(steam_login.time, "monotonic", Mock(side_effect=[0, 11]))
    monkeypatch.setenv("SteamAppId", "original")
    monkeypatch.setenv("SteamGameId", "original")
    with pytest.raises(SessionUnavailable):
        steam_login._login("/operator/library.so")
    api.SteamAPI_ISteamUser_CancelAuthTicket.assert_called_once_with(123, 456)
    api.SteamAPI_Shutdown.assert_called_once()


@pytest.mark.parametrize("refresh,retry", [(0, 30), (21601, 30), (60, 0), (60, 301)])
def test_invalid_policy_is_rejected(refresh, retry):
    with pytest.raises(ValueError):
        ManagedVerifierSession(Mock(), refresh_seconds=refresh, retry_seconds=retry)


@pytest.fixture
def backend_configuration(monkeypatch, tmp_path):
    import os

    for key in tuple(os.environ):
        if key.startswith("GAME_JOIN_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_KEY", "test-admin")
    library = tmp_path / "libsteam_api.so"
    library.touch()
    return library


def test_backend_acquires_native_session_at_startup(backend_configuration, monkeypatch):
    monkeypatch.setenv("GAME_JOIN_VERIFIER_STEAM_LIBRARY", str(backend_configuration))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", "ABC")
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    from server_browser_backend.main import create_default_app

    monkeypatch.setattr(
        "server_browser_backend.main.SteamSessionLogin",
        lambda path, playfab_id: lambda: "managed-session",
    )

    app = create_default_app()
    session = app.browser_api.game_join.verifier._session_ticket
    assert isinstance(session, ManagedVerifierSession)
    assert session._ticket == "managed-session"


def test_static_session_ignores_refresh_interval(backend_configuration, monkeypatch):
    from server_browser_backend.main import _configured_verifier_session

    monkeypatch.setenv("GAME_JOIN_VERIFIER_SESSION_TICKET", "static")
    monkeypatch.setenv("GAME_JOIN_VERIFIER_REFRESH_SECONDS", "unused")
    assert _configured_verifier_session() == "static"


@pytest.mark.parametrize(
    "settings",
    [
        {"GAME_JOIN_VERIFIER_STEAM_LIBRARY": "LIBRARY"},
        {"GAME_JOIN_VERIFIER_PLAYFAB_ID": "ABC"},
        {
            "GAME_JOIN_VERIFIER_STEAM_LIBRARY": "LIBRARY",
            "GAME_JOIN_VERIFIER_PLAYFAB_ID": "ABC",
            "GAME_JOIN_VERIFIER_SESSION_TICKET": "static",
        },
        {
            "GAME_JOIN_VERIFIER_STEAM_LIBRARY": "LIBRARY",
            "GAME_JOIN_VERIFIER_PLAYFAB_ID": "ABC",
            "GAME_JOIN_VERIFIER_REFRESH_SECONDS": "0",
        },
    ],
)
def test_backend_rejects_ambiguous_or_partial_login_configuration(
    backend_configuration, monkeypatch, settings
):
    from server_browser_backend.main import create_default_app

    for key, value in settings.items():
        monkeypatch.setenv(
            key, str(backend_configuration) if value == "LIBRARY" else value
        )
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    with pytest.raises(ValueError):
        create_default_app()
