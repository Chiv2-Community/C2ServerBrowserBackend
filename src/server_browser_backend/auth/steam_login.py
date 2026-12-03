"""Acquire verifier sessions from a local, signed-in Steam client.

Native Steam code runs in a bounded child process. Tickets never enter command
arguments, files, or application logs. Supply the Steamworks library separately.
"""

from __future__ import annotations

import ctypes
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from server_browser_backend.auth.game_identity import _NoRedirect
from server_browser_backend.auth.verifier_session import (
    SessionUnavailable,
    valid_session,
)


@dataclass(frozen=True)
class PlayFabSession:
    playfab_id: str
    session_ticket: str = field(repr=False)

    def child_output(self, session_pipe: bool) -> dict[str, str | bool]:
        if session_pipe:
            return {"PlayFabId": self.playfab_id, "SessionTicket": self.session_ticket}
        return {"PlayFabId": self.playfab_id, "session_acquired": True}


class _ChildSessionLogin:
    def __init__(
        self, module: str, source: Path, playfab_id: str, *extra_args: str
    ):
        if not source.is_absolute() or not source.is_file():
            raise ValueError("Verifier source must be an existing absolute path")
        if re.fullmatch(r"[0-9A-Fa-f]{1,64}", playfab_id) is None:
            raise ValueError("Invalid verifier PlayFab ID")
        self._module = module
        self._source = source
        self._extra_args = extra_args
        self._playfab_id = playfab_id.upper()

    def __call__(self) -> str:
        return _session_from_child(
            self._module, self._source, self._playfab_id, extra_args=self._extra_args,
        )


class SteamSessionLogin(_ChildSessionLogin):
    def __init__(self, library: Path, playfab_id: str):
        super().__init__(__name__, library, playfab_id)


def _session_from_child(
    module: str, source: Path, playfab_id: str, *, extra_args: tuple[str, ...] = ()
) -> str:
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                module,
                "--session-pipe",
                *extra_args,
                str(source),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
        if result.returncode or len(result.stdout) > 65536:
            raise ValueError()
        # Steam may write initialization diagnostics before our final line.
        payload = json.loads(result.stdout.splitlines()[-1])
        ticket = payload["SessionTicket"]
        if payload["PlayFabId"] != playfab_id or not valid_session(ticket):
            raise ValueError()
        return ticket
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ):
        raise SessionUnavailable("Verifier Steam login unavailable") from None


class _Callback(ctypes.Structure):
    _fields_ = [
        ("user", ctypes.c_int),
        ("id", ctypes.c_int),
        ("data", ctypes.c_void_p),
        ("size", ctypes.c_int),
    ]


class _WebTicket(ctypes.Structure):
    _fields_ = [
        ("handle", ctypes.c_uint),
        ("result", ctypes.c_int),
        ("size", ctypes.c_int),
        ("ticket", ctypes.c_ubyte * 2560),
    ]


def _login(library: str) -> PlayFabSession:
    # These are fixed application/title identities, not client-controlled URLs.
    os.environ["SteamAppId"] = "1824220"
    os.environ["SteamGameId"] = "1824220"
    api = ctypes.CDLL(library)

    def function(name, arguments, result=None):
        method = getattr(api, name)
        method.argtypes = arguments
        method.restype = result
        return method

    init = function("SteamAPI_InitFlat", [ctypes.c_void_p], ctypes.c_int)
    if init(ctypes.create_string_buffer(1024)) != 0:
        raise SessionUnavailable()
    handle = None
    try:
        user = function("SteamAPI_SteamUser_v023", [], ctypes.c_void_p)()
        logged_on = function(
            "SteamAPI_ISteamUser_BLoggedOn", [ctypes.c_void_p], ctypes.c_bool
        )
        if not user or not logged_on(user):
            raise SessionUnavailable()
        pipe = function("SteamAPI_GetHSteamPipe", [], ctypes.c_int)()
        function("SteamAPI_ManualDispatch_Init", [])()
        frame = function("SteamAPI_ManualDispatch_RunFrame", [ctypes.c_int])
        next_callback = function(
            "SteamAPI_ManualDispatch_GetNextCallback",
            [ctypes.c_int, ctypes.POINTER(_Callback)],
            ctypes.c_bool,
        )
        free_callback = function(
            "SteamAPI_ManualDispatch_FreeLastCallback", [ctypes.c_int]
        )
        handle = function(
            "SteamAPI_ISteamUser_GetAuthTicketForWebApi",
            [ctypes.c_void_p, ctypes.c_char_p],
            ctypes.c_uint,
        )(user, b"AzurePlayFab")
        if not handle:
            raise SessionUnavailable()
        deadline = time.monotonic() + 10
        ticket = None
        while time.monotonic() < deadline and ticket is None:
            frame(pipe)
            callback = _Callback()
            while next_callback(pipe, ctypes.byref(callback)):
                try:
                    if callback.id != 168 or callback.size != ctypes.sizeof(_WebTicket):
                        continue
                    response = _WebTicket.from_buffer_copy(
                        ctypes.string_at(callback.data, callback.size)
                    )
                    if response.handle == handle:
                        if response.result != 1 or not 0 < response.size <= 2560:
                            raise SessionUnavailable()
                        ticket = bytes(response.ticket[: response.size]).hex()
                finally:
                    free_callback(pipe)
            time.sleep(0.05)
        if ticket is None:
            raise SessionUnavailable()
        return _exchange_ticket(ticket, service_specific=True)
    finally:
        if handle:
            function(
                "SteamAPI_ISteamUser_CancelAuthTicket",
                [ctypes.c_void_p, ctypes.c_uint],
            )(user, handle)
        function("SteamAPI_Shutdown", [])()


def _exchange_ticket(ticket: str, *, service_specific: bool) -> PlayFabSession:
    """Read only the verifier session from PlayFab's Client/LoginWithSteam."""
    request = urllib.request.Request(
        "https://EBF8D.playfabapi.com/Client/LoginWithSteam",
        data=json.dumps(
            {
                "TitleId": "EBF8D",
                "CreateAccount": False,
                "SteamTicket": ticket,
                "TicketIsServiceSpecific": service_specific,
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(request, timeout=5) as response:
        body = response.read(65537)
        if response.status != 200 or len(body) > 65536:
            raise SessionUnavailable()
    payload = json.loads(body)
    if type(payload.get("code")) is not int or payload["code"] != 200:
        raise SessionUnavailable()
    data = payload["data"]
    if (
        type(data) is not dict
        or not valid_session(data.get("SessionTicket"))
        or not isinstance(data.get("PlayFabId"), str)
        or re.fullmatch(r"[0-9A-F]{1,64}", data["PlayFabId"]) is None
        or data.get("NewlyCreated") is not False
    ):
        raise SessionUnavailable()
    return PlayFabSession(data["PlayFabId"], data["SessionTicket"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Check the local Steam verifier login."
    )
    parser.add_argument(
        "library", help="Absolute path to the Steamworks native library"
    )
    parser.add_argument("--session-pipe", action="store_true", help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    try:
        value = _login(arguments.library)
    except Exception:
        # Native/library/HTTP diagnostics can contain credentials. The parent
        # uses only the exit code and discards all child stderr.
        sys.exit("Verifier Steam login unavailable")
    print(json.dumps(value.child_output(arguments.session_pipe)), flush=True)
