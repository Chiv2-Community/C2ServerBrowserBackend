"""Interactive Steam QR approval and private verifier-session provisioning."""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import TypeVar

import betterproto
import qrcode
from steam.protobufs import auth

from server_browser_backend.auth.game_identity import _NoRedirect
from server_browser_backend.auth.steamio_login import _login
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    session_file,
    validate_steam_token,
    write_credentials,
)
from server_browser_backend.auth.verifier_session import SessionUnavailable


# Steam's QR Web API uses device_details (3) and website_id (4). steamio
# 1b11de74 only defines begin request fields 1/2; encode this request locally.
# Poll requests and both responses use the pinned generated bindings.
@dataclass
class _Device(betterproto.Message):
    name: str = betterproto.string_field(1)
    platform: int = betterproto.enum_field(2)
    os_type: int = betterproto.int32_field(3)


@dataclass
class _Begin(betterproto.Message):
    name: str = betterproto.string_field(1)
    platform: int = betterproto.enum_field(2)
    details: _Device = betterproto.message_field(3)
    website: str = betterproto.string_field(4)


_Response = TypeVar("_Response", bound=betterproto.Message)


def _auth_call(
    method: str, request: betterproto.Message, result: _Response, *, timeout: float = 12
) -> _Response:
    encoded = base64.b64encode(betterproto.Message.__bytes__(request)).decode("ascii")
    request_http = urllib.request.Request(
        f"https://api.steampowered.com/IAuthenticationService/{method}/v1/",
        data=urllib.parse.urlencode({"input_protobuf_encoded": encoded}).encode(),
        headers={"User-Agent": "server-browser-verifier/1"},
    )
    with urllib.request.build_opener(_NoRedirect()).open(
        request_http, timeout=timeout
    ) as response:
        raw = response.read(65537)
        if len(raw) > 65536 or response.headers.get("x-eresult", "1") != "1":
            raise SessionUnavailable()
    if not raw:
        return result
    if raw.startswith(b"{"):
        value = json.loads(raw)["response"]
        if not isinstance(value, dict):
            raise SessionUnavailable()
        if isinstance(result, auth.BeginAuthSessionViaQrResponse):
            # betterproto's JSON bytes decoder silently discards non-base64 bytes.
            request_id = base64.b64decode(value.pop("request_id"), validate=True)
            result.from_dict(value)
            result.request_id = request_id
        else:
            result.from_dict(value)
    else:
        result.parse(raw)
    return result


def _display_qr(url: str) -> None:
    if (
        not url.startswith("https://s.team/q/")
        or len(url) > 2048
        or any(c.isspace() for c in url)
    ):
        raise SessionUnavailable()
    code = qrcode.QRCode(border=4)
    code.add_data(url)
    code.make(fit=True)
    print("Scan with Steam Mobile and approve the dedicated verifier account:")
    code.print_ascii(invert=True)


def _qr_refresh_token(timeout: float) -> str:
    deadline = time.monotonic() + timeout
    name = "Chivalry 2 server-browser verifier"
    response = _auth_call(
        "BeginAuthSessionViaQR",
        _Begin(
            name=name,
            platform=1,
            details=_Device(name=name, platform=1, os_type=-203),
            website="Client",
        ),
        auth.BeginAuthSessionViaQrResponse(),
        timeout=min(12, timeout),
    )
    if time.monotonic() >= deadline:
        raise SessionUnavailable()
    client_id = response.client_id
    if not client_id or not response.request_id:
        raise SessionUnavailable()
    interval = max(1.0, min(10.0, response.interval or 3))
    _display_qr(response.challenge_url)
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SessionUnavailable()
        result = _auth_call(
            "PollAuthSessionStatus",
            auth.PollAuthSessionStatusRequest(
                client_id=client_id, request_id=response.request_id
            ),
            auth.PollAuthSessionStatusResponse(),
            timeout=min(12, remaining),
        )
        if time.monotonic() >= deadline:
            raise SessionUnavailable()
        if result.refresh_token and result.access_token:
            return validate_steam_token(result.refresh_token)
        if result.new_client_id:
            client_id = result.new_client_id
        if result.new_challenge_url:
            _display_qr(result.new_challenge_url)
        time.sleep(min(interval, max(0, deadline - time.monotonic())))


def bootstrap(timeout: float) -> None:
    path = session_file()
    expected_id = os.environ.get("GAME_JOIN_VERIFIER_PLAYFAB_ID")
    existing = path.exists() or path.is_symlink()
    if existing:
        read_credentials(path)
    refresh_token = _qr_refresh_token(timeout)
    print("Steam approved. Acquiring the verifier session...")
    result = asyncio.run(_login(refresh_token))
    if expected_id and result.session.playfab_id != expected_id.upper():
        raise SessionUnavailable()
    write_credentials(
        path,
        {
            "version": 1,
            "steam_refresh_token": result.refresh_token,
            "playfab_id": result.session.playfab_id,
            "playfab_session_ticket": result.session.session_ticket,
            "updated_at": time.time(),
        },
        create_only=not existing,
    )
    print("Verifier session saved. The backend can now use this credential file.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Approve and save a verifier session using a terminal QR code."
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300,
        help="QR approval deadline in seconds (default: 300)",
    )
    args = parser.parse_args()
    if not 1 <= args.timeout <= 600:
        parser.error("--timeout must be between 1 and 600 seconds")
    logging.disable(logging.CRITICAL)
    try:
        bootstrap(args.timeout)
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "Verifier bootstrap unavailable. Check configuration and retry."
        ) from None


if __name__ == "__main__":
    main()
