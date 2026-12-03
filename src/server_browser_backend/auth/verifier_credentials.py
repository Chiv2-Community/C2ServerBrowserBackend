"""Private, atomic storage shared by QR bootstrap and verifier renewal."""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

from server_browser_backend.auth.verifier_session import (
    SessionUnavailable,
    valid_session,
)

_MAX_SESSION_BYTES = 65536


def validate_steam_token(token: object) -> str:
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,16384}", token):
        raise SessionUnavailable()
    return token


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
    updated_at = value.get("updated_at")
    if (
        type(value.get("version")) is not int or value["version"] != 1
        or not isinstance(value.get("playfab_id"), str)
        or re.fullmatch(r"[0-9A-F]{1,64}", value["playfab_id"]) is None
        or not valid_session(value.get("playfab_session_ticket"))
        or not isinstance(updated_at, (int, float)) or isinstance(updated_at, bool)
        or not 0 <= updated_at <= sys.float_info.max
    ):
        raise SessionUnavailable()
    validate_steam_token(value.get("steam_refresh_token"))
    if "steam_access_token" in value:  # Legacy version-1 files.
        validate_steam_token(value["steam_access_token"])
    return value


def read_private_bytes(path: Path, max_bytes: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or not 0 < info.st_size <= max_bytes
        ):
            raise SessionUnavailable()
        raw = source.read(max_bytes + 1)
        if not 0 < len(raw) <= max_bytes:
            raise SessionUnavailable()
        return raw


def read_credentials(path: Path) -> dict:
    try:
        return validate_credentials(json.loads(read_private_bytes(path, _MAX_SESSION_BYTES)))
    except (OSError, ValueError, TypeError):
        raise SessionUnavailable() from None


def write_credentials(
    path: Path, value: dict, *, create_only: bool = False, renewing: dict | None = None
) -> None:
    record = validate_credentials(value).copy()
    record.pop("steam_access_token", None)
    raw = json.dumps(record).encode("utf-8")
    if len(raw) > _MAX_SESSION_BYTES:
        raise SessionUnavailable()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = path.parent.stat()
    if directory.st_mode & 0o022:
        raise SessionUnavailable()
    replace = not create_only and (path.exists() or path.is_symlink())
    fd, temporary = tempfile.mkstemp(prefix=".verifier-session-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        if replace or renewing is not None:
            # The credential inode changes on replacement. Lock its stable
            # directory across the snapshot check and rename, not during login.
            import fcntl

            dir_fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
            try:
                fcntl.flock(dir_fd, fcntl.LOCK_EX)
                current = read_credentials(path)
                if renewing is not None and current != renewing:
                    raise SessionUnavailable()
                os.replace(temporary, path)
            finally:
                os.close(dir_fd)
        else:
            try:
                os.link(temporary, path)
            except FileExistsError:
                raise SessionUnavailable() from None
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
