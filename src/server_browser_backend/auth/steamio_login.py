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
from pathlib import Path

from server_browser_backend.auth.steam_login import (
    _exchange_ticket,
    _session_from_child,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable


class SteamioSessionLogin:
    def __init__(self, token_file: Path, playfab_id: str):
        if not token_file.is_absolute() or not token_file.is_file():
            raise ValueError("Verifier token file must be an existing absolute path")
        if re.fullmatch(r"[0-9A-Fa-f]{1,64}", playfab_id) is None:
            raise ValueError("Invalid verifier PlayFab ID")
        self._token_file = token_file
        self._playfab_id = playfab_id.upper()

    def __call__(self) -> str:
        return _session_from_child(
            "server_browser_backend.auth.steamio_login",
            self._token_file,
            self._playfab_id,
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
                    return await asyncio.to_thread(
                        _exchange_ticket,
                        _playfab_ticket(bytes(ticket)),
                        service_specific=False,
                    )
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check headless verifier login.")
    parser.add_argument("token_file", type=Path)
    parser.add_argument("--session-pipe", action="store_true", help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        value = asyncio.run(_login(_read_token(arguments.token_file)))
    except Exception:
        sys.exit("Verifier Steam login unavailable")
    if not arguments.session_pipe:
        value = {"PlayFabId": value["PlayFabId"], "session_acquired": True}
    print(json.dumps(value), flush=True)
