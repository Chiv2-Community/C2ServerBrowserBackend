"""Headless verifier login using the pinned security fork of steamio."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import stat
import sys
import time
from pathlib import Path

from server_browser_backend.auth.steam_login import (
    _exchange_ticket,
    _session_from_child,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    write_credentials,
)


class SteamioSessionLogin:
    def __init__(
        self, token_file: Path, playfab_id: str, *, stored_session: bool = False
    ):
        if not token_file.is_absolute() or not token_file.is_file():
            raise ValueError("Verifier token file must be an existing absolute path")
        if re.fullmatch(r"[0-9A-Fa-f]{1,64}", playfab_id) is None:
            raise ValueError("Invalid verifier PlayFab ID")
        self._token_file = token_file
        self._playfab_id = playfab_id.upper()
        self._stored_session = stored_session

    def __call__(self) -> str:
        return _session_from_child(
            "server_browser_backend.auth.steamio_login",
            self._token_file,
            self._playfab_id,
            extra_args=("--stored-session",) if self._stored_session else (),
        )


def _read_token(path: Path) -> str:
    # Do not follow symlinks or accept credentials readable by other users.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or not 0 < info.st_size <= 16384
        ):
            raise SessionUnavailable()
        token = source.read(16385).decode("ascii").strip()
    if not token or len(token) > 16384 or any(c.isspace() for c in token):
        raise SessionUnavailable()
    return token


async def _login(token: str) -> dict:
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
                    session["SteamRefreshToken"] = client.refresh_token or token
                    return session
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


async def _stored_login(path: Path) -> dict:
    saved = read_credentials(path)
    value = await _login(saved["steam_refresh_token"])
    if value["PlayFabId"] != saved["playfab_id"]:
        raise SessionUnavailable()
    write_credentials(
        path,
        {
            **saved,
            "steam_refresh_token": value["SteamRefreshToken"],
            "playfab_session_ticket": value["SessionTicket"],
            "updated_at": time.time(),
        },
    )
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check headless verifier login.")
    parser.add_argument("token_file", type=Path)
    parser.add_argument("--session-pipe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--stored-session", action="store_true", help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        if arguments.stored_session:
            value = asyncio.run(_stored_login(arguments.token_file))
        else:
            value = asyncio.run(_login(_read_token(arguments.token_file)))
    except Exception:
        sys.exit("Verifier Steam login unavailable")
    if not arguments.session_pipe:
        value = {"PlayFabId": value["PlayFabId"], "session_acquired": True}
    print(json.dumps(value), flush=True)
