"""Headless verifier login using the pinned security fork of steamio."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from server_browser_backend.auth.steam_login import (
    PlayFabSession,
    _exchange_ticket,
    _ChildSessionLogin,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    read_private_bytes,
    validate_steam_token,
    write_credentials,
)


class SteamioSessionLogin(_ChildSessionLogin):
    def __init__(
        self, token_file: Path, playfab_id: str, *, stored_session: bool = False
    ):
        args = ("--stored-session", playfab_id.upper()) if stored_session else ()
        super().__init__(__name__, token_file, playfab_id, *args)


def _read_token(path: Path) -> str:
    raw = read_private_bytes(path, 16384).strip()
    return validate_steam_token(raw.decode("latin-1"))


@dataclass(frozen=True)
class SteamRefreshResult:
    session: PlayFabSession
    refresh_token: str = field(repr=False)


async def _login(token: str) -> SteamRefreshResult:
    import steam

    # No password/Steam Guard prompts in unattended helpers.
    class Client(steam.Client):
        async def code(self) -> str:
            raise SessionUnavailable()

    async with Client() as client:
        login = asyncio.create_task(client.login(refresh_token=token))
        try:
            async with asyncio.timeout(24):
                await client.wait_until_ready()
                async with client.get_app(
                    1824220
                ).create_authentication_ticket() as ticket:
                    session = await asyncio.to_thread(
                        _exchange_ticket,
                        _playfab_ticket(bytes(ticket)),
                        service_specific=False,
                    )
                    return SteamRefreshResult(session, client.refresh_token or token)
        finally:
            try:
                await client.close()
            finally:
                login.cancel()
                await asyncio.gather(login, return_exceptions=True)


def _playfab_ticket(serialized: bytes) -> str:
    # PlayFab needs the raw ticket, without steamio's extra uint32(20) prefix.
    if len(serialized) <= 4 or not serialized.startswith(b"\x14\x00\x00\x00"):
        raise SessionUnavailable()
    return serialized[4:].hex()


async def _stored_login(path: Path, expected_id: str) -> SteamRefreshResult:
    saved = read_credentials(path)
    if saved["playfab_id"] != expected_id:
        raise SessionUnavailable()
    value = await _login(saved["steam_refresh_token"])
    if value.session.playfab_id != saved["playfab_id"]:
        raise SessionUnavailable()
    write_credentials(
        path,
        {
            **saved,
            "steam_refresh_token": value.refresh_token,
            "playfab_session_ticket": value.session.session_ticket,
            "updated_at": time.time(),
        },
        renewing=saved,
    )
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Check headless verifier login.")
    parser.add_argument("token_file", type=Path)
    parser.add_argument("--session-pipe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--stored-session", metavar="PLAYFAB_ID", help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        if arguments.stored_session is not None:
            value = asyncio.run(_stored_login(arguments.token_file, arguments.stored_session))
        else:
            value = asyncio.run(_login(_read_token(arguments.token_file)))
    except Exception:
        sys.exit("Verifier Steam login unavailable")
    print(json.dumps(value.session.child_output(arguments.session_pipe)), flush=True)


if __name__ == "__main__":
    main()
