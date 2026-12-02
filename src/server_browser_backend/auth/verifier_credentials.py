"""Private, atomic storage shared by QR bootstrap and verifier renewal."""

from __future__ import annotations

import json
import math
import os
import re
import stat
import tempfile
from pathlib import Path

from server_browser_backend.auth.verifier_session import (
    SessionUnavailable,
    valid_session,
)


def session_file() -> Path:
    return Path(
        os.environ.get(
            "STEAM_SESSION_FILE",
            str(Path(os.environ.get("CONFIG_DIR", "config")) / "verifier-session.json"),
        )
    ).absolute()


def validate_credentials(value: object) -> dict:
    if not isinstance(value, dict):
        raise SessionUnavailable()
    if (
        value.get("version") != 1
        or not isinstance(value.get("playfab_id"), str)
        or re.fullmatch(r"[0-9A-F]{1,64}", value["playfab_id"]) is None
        or not valid_session(value.get("playfab_session_ticket"))
        or not isinstance(value.get("updated_at"), (int, float))
        or not math.isfinite(value["updated_at"])
        or value["updated_at"] < 0
    ):
        raise SessionUnavailable()
    for name in ("steam_refresh_token", "steam_access_token"):
        token = value.get(name)
        if (
            not isinstance(token, str)
            or not 0 < len(token) <= 16384
            or any(not 33 <= ord(char) <= 126 for char in token)
        ):
            raise SessionUnavailable()
    return value


def read_credentials(path: Path) -> dict:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_mode & 0o077
                or not 0 < info.st_size <= 65536
            ):
                raise SessionUnavailable()
            return validate_credentials(json.loads(source.read(65537)))
    except (OSError, ValueError, TypeError):
        raise SessionUnavailable() from None


def write_credentials(path: Path, value: dict) -> None:
    validate_credentials(value)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = path.parent.stat()
    if directory.st_mode & 0o022:
        raise SessionUnavailable()
    if path.exists() or path.is_symlink():
        read_credentials(path)
    fd, temporary = tempfile.mkstemp(prefix=".verifier-session-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as output:
            json.dump(value, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
