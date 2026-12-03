import asyncio
import json
import logging
import subprocess
import sys
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from server_browser_backend.auth import steamio_login
from server_browser_backend.auth.steam_login import PlayFabSession, _exchange_ticket
from server_browser_backend.auth.steamio_login import SteamRefreshResult
from server_browser_backend.auth.verifier_session import (
    ManagedVerifierSession,
    SessionUnavailable,
)


@pytest.mark.parametrize("pipe", [True, False])
def test_child_outputs_only_requested_session_fields(monkeypatch, capsys, pipe):
    monkeypatch.setattr(logging, "disable", Mock())
    monkeypatch.setattr(sys, "argv", ["helper", "session.json", "--stored-session", "ABC"]
                        + (["--session-pipe"] if pipe else []))
    monkeypatch.setattr(steamio_login, "_stored_login", AsyncMock(return_value=SteamRefreshResult(
        PlayFabSession("ABC", "private-ticket"), "private-refresh",
    )))
    steamio_login.main()
    expected = {"SessionTicket": "private-ticket"} if pipe else {"session_acquired": True}
    assert json.loads(capsys.readouterr().out) == {"PlayFabId": "ABC", **expected}


@pytest.mark.parametrize("service_specific", [True, False])
def test_playfab_exchange_reads_only_existing_account_session(monkeypatch, service_specific):
    opener = MagicMock()
    monkeypatch.setattr("urllib.request.build_opener", lambda *_: opener)
    response = opener.open.return_value.__enter__.return_value
    response.status = 200
    data = {"SessionTicket": "private-ticket", "PlayFabId": "ABC", "NewlyCreated": False}
    response.read.return_value = json.dumps({"code": 200, "data": data}).encode()
    session = _exchange_ticket("private-steam", service_specific=service_specific)
    request = opener.open.call_args.args[0]
    assert request.full_url == "https://EBF8D.playfabapi.com/Client/LoginWithSteam"
    assert json.loads(request.data) == {
        "TitleId": "EBF8D", "CreateAccount": False, "SteamTicket": "private-steam",
        "TicketIsServiceSpecific": service_specific,
    }
    assert session == PlayFabSession("ABC", "private-ticket")
    assert "private-" not in repr(SteamRefreshResult(session, "private-refresh"))
    data["NewlyCreated"] = True
    response.read.return_value = json.dumps({"code": 200, "data": data}).encode()
    with pytest.raises(SessionUnavailable):
        _exchange_ticket("private-steam", service_specific=service_specific)


def test_token_file_is_private_bounded_and_not_a_symlink(tmp_path):
    path = tmp_path / "refresh-token"
    path.write_text("private-refresh\n")
    path.chmod(0o600)
    assert steamio_login._read_token(path) == "private-refresh"
    for mode in (0o644, 0o660):
        path.chmod(mode)
        with pytest.raises(SessionUnavailable):
            steamio_login._read_token(path)
    path.chmod(0o600)
    path.write_bytes(b"x" * 16384)
    assert steamio_login._read_token(path) == "x" * 16384
    for content in ("", "x" * 16385, "x" * 16384 + "\n", "token with whitespace", "x\0y", "x\x7fy", "é"):
        path.write_text(content)
        with pytest.raises(SessionUnavailable):
            steamio_login._read_token(path)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(OSError):
        steamio_login._read_token(link)


@pytest.mark.parametrize(
    "output,accepted",
    [
        (b'{"SessionTicket":"private-ticket","PlayFabId":"ABC"}', True),
        (b'{"SessionTicket":"private-ticket","PlayFabId":"DEF"}', False),
        (b'{"SessionTicket":"","PlayFabId":"ABC"}', False),
        (b"private-invalid", False),
    ],
)
@pytest.mark.parametrize("stored", [True, False])
def test_child_uses_only_token_path_and_pins_account(
    tmp_path, monkeypatch, output, accepted, stored
):
    path = tmp_path / "token"
    path.write_text("private-refresh")
    run = Mock(return_value=subprocess.CompletedProcess([], 0, output))
    monkeypatch.setattr(subprocess, "run", run)
    provider = steamio_login.SteamioSessionLogin(path, "abc", stored_session=stored)
    if accepted:
        assert provider() == "private-ticket"
    else:
        with pytest.raises(SessionUnavailable) as error:
            provider()
        assert "private-" not in str(error.value)
    assert "private-" not in repr(run.call_args)
    assert run.call_args.kwargs["timeout"] == 30
    assert run.call_args.kwargs["stdin"] is subprocess.DEVNULL
    assert run.call_args.kwargs["stderr"] is subprocess.DEVNULL
    assert "steamio_login" in run.call_args.args[0][2]
    assert run.call_args.args[0][4:-1] == (["--stored-session", "ABC"] if stored else [])


@pytest.mark.parametrize("fail", [False, True])
def test_legacy_ticket_exchange_is_inside_activation_and_cleanup(
    tmp_path, monkeypatch, fail
):
    import steam

    events = []
    ticket = object.__new__(steam.AuthenticationTicket)
    ticket._ticket = steam.utils.StructIO(b"ticket")

    class Client:
        refresh_token = "private-refresh"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            events.append("exit")

        async def login(self, *, refresh_token):
            assert refresh_token == "private-refresh"
            await asyncio.Event().wait()

        async def wait_until_ready(self):
            pass

        def get_app(self, app_id):
            assert app_id == 1824220
            return self

        @asynccontextmanager
        async def create_authentication_ticket(self):
            events.append("activate")
            try:
                yield ticket
            finally:
                events.append("revoke")

        async def close(self):
            events.append("close")

    def exchange(ticket, *, service_specific):
        assert events == ["activate"]
        assert ticket == b"ticket".hex()
        assert service_specific is False
        if fail:
            raise OSError("private-error")
        return PlayFabSession("ABC", "session")

    monkeypatch.setattr(steam, "Client", Client)
    monkeypatch.setattr(steamio_login, "_exchange_ticket", exchange)
    if fail:
        with pytest.raises(OSError):
            asyncio.run(steamio_login._login("private-refresh"))
    else:
        assert (
            asyncio.run(steamio_login._login("private-refresh")).session.playfab_id == "ABC"
        )
    assert events == ["activate", "revoke", "close", "exit"]


@pytest.mark.parametrize("serialized", [b"", b"\x14\x00\x00\x00", b"invalid-ticket"])
def test_playfab_ticket_rejects_unexpected_serialization(serialized):
    with pytest.raises(SessionUnavailable):
        steamio_login._playfab_ticket(serialized)


def test_backend_acquires_headless_session_at_startup(tmp_path, monkeypatch):
    import os
    from server_browser_backend.main import create_default_app

    monkeypatch.setattr(
        "server_browser_backend.main.SteamioSessionLogin",
        lambda path, playfab_id: lambda: "managed-session",
    )

    for key in tuple(os.environ):
        if key.startswith("GAME_JOIN_"):
            monkeypatch.delenv(key)
    path = tmp_path / "token"
    path.touch()
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_STEAM_REFRESH_TOKEN_FILE", str(path))
    monkeypatch.setenv("GAME_JOIN_VERIFIER_PLAYFAB_ID", "ABC")
    monkeypatch.setenv("GAME_JOIN_AUDIENCE", "https://browser.example")
    session = create_default_app().browser_api.game_join.verifier._session_ticket
    assert isinstance(session, ManagedVerifierSession)
    assert session._ticket == "managed-session"
    monkeypatch.setenv("GAME_JOIN_VERIFIER_STEAM_LIBRARY", str(path))
    with pytest.raises(ValueError):
        create_default_app()
    monkeypatch.delenv("GAME_JOIN_VERIFIER_STEAM_LIBRARY")
    monkeypatch.setenv("GAME_JOIN_VERIFIER_SESSION_TICKET", "static")
    with pytest.raises(ValueError):
        create_default_app()
