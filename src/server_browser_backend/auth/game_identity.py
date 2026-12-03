"""Verify public account-control proofs, never a joining player's credential.

Upstream contract: PlayFab/API_Specs@80e104aa, Client/GetUserData.
The independent verifier session is backend-owned, never client supplied.
"""

from __future__ import annotations

import http.client
import json
import hmac
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from server_browser_backend.auth.verifier_session import (
    ManagedVerifierSession,
    SessionUnavailable,
    valid_session,
)


class InvalidGameCredential(Exception):
    """Rejected account-control proof; never includes secrets."""


class GameIdentityUnavailable(Exception):
    """Verification could not complete. Never treat this as authenticated."""


class _SessionRejected(GameIdentityUnavailable):
    """PlayFab explicitly rejected the verifier's legacy session ticket."""


@dataclass(frozen=True)
class VerifiedGameIdentity:
    playfab_id: str

    def __post_init__(self):
        if (
            not isinstance(self.playfab_id, str)
            or re.fullmatch(r"[0-9A-Fa-f]{1,64}", self.playfab_id) is None
        ):
            raise ValueError("Invalid PlayFab identity")
        object.__setattr__(self, "playfab_id", self.playfab_id.upper())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class PlayFabIdentityVerifier:
    """Fixed HTTPS public-data reader using the verifier's own bearer credential."""

    def __init__(
        self,
        session_ticket: str | ManagedVerifierSession,
        title_id: str = "EBF8D",
        *,
        timeout: float = 5,
    ):
        if (
            not isinstance(title_id, str)
            or re.fullmatch(r"[A-Za-z0-9]{1,16}", title_id) is None
        ):
            raise ValueError("Invalid PlayFab title ID")
        if not 0 < timeout <= 30:
            raise ValueError("Invalid verification timeout")
        if not isinstance(session_ticket, ManagedVerifierSession) and not valid_session(
            session_ticket
        ):
            raise ValueError("Invalid verifier session configuration")
        self._session_ticket = session_ticket
        self.url = f"https://{title_id}.playfabapi.com/Client/GetUserData"
        self.timeout = timeout
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect()
        )

    def _call(self, operation: str, body: dict) -> dict:
        session = self._session_ticket
        if isinstance(session, str):
            return self._request(operation, body, session)
        try:
            ticket = session.ticket()
            try:
                return self._request(operation, body, ticket)
            except _SessionRejected:
                session.invalidate(ticket)
            ticket = session.ticket()
            try:
                return self._request(operation, body, ticket)
            except _SessionRejected:
                session.invalidate(ticket, cooldown=True)
                raise
        except SessionUnavailable:
            raise GameIdentityUnavailable("Verifier login unavailable") from None

    def _request(self, operation: str, body: dict, ticket: str) -> dict:
        # Operations are selected internally, never from a client-supplied URL.
        request = urllib.request.Request(
            self.url.rsplit("/", 1)[0] + "/" + operation,
            data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Authorization": ticket,
            },
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                if response.status != 200:
                    raise GameIdentityUnavailable(
                        "Game identity verification unavailable"
                    )
                response_body = response.read(65537)
            if len(response_body) > 65536:
                raise GameIdentityUnavailable("Game identity response exceeds limit")
        except urllib.error.HTTPError as error:
            # Only explicit legacy-session failures trigger re-login. Policy
            # rejection, throttling and dependency outages must not churn logins.
            try:
                with error:
                    raw = error.read(65537)
                payload = json.loads(raw) if len(raw) <= 65536 else None
                rejected = (
                    error.code in {400, 401, 403}
                    and isinstance(payload, dict)
                    and type(payload.get("errorCode")) is int
                    and payload["errorCode"] in {1074, 1100}
                    and payload.get("error")
                    == {1074: "NotAuthenticated", 1100: "InvalidSessionTicket"}[
                        payload["errorCode"]
                    ]
                )
            except (ValueError, OSError, http.client.HTTPException, RecursionError):
                rejected = False
            if rejected:
                raise _SessionRejected("Verifier session rejected") from None
            raise GameIdentityUnavailable(
                "Game identity verification unavailable"
            ) from None
        except (OSError, TimeoutError, http.client.HTTPException):
            raise GameIdentityUnavailable(
                "Game identity verification unavailable"
            ) from None
        try:
            payload = json.loads(response_body)
            if type(payload.get("code")) is not int or payload["code"] != 200:
                raise ValueError()
            if type(payload.get("data")) is not dict:
                raise ValueError()
            return payload["data"]
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            raise GameIdentityUnavailable("Invalid game identity response") from None

    def verify(self, playfab_id: str, proof: str) -> VerifiedGameIdentity:
        identity = VerifiedGameIdentity(playfab_id)
        if (
            not isinstance(proof, str)
            or re.fullmatch(r"uc-proof-v1:[0-9a-f]{64}", proof) is None
        ):
            raise InvalidGameCredential("Invalid account-control proof")
        payload = self._call(
            "GetUserData",
            {"PlayFabId": identity.playfab_id, "Keys": ["UnchainedJoin_v1"]},
        )
        try:
            data = payload["Data"]
            if type(data) is not dict:
                raise ValueError()
            record = data.get("UnchainedJoin_v1")
            if record is None:
                raise InvalidGameCredential("Account-control proof missing")
            if type(record) is not dict or type(record.get("Value")) is not str:
                raise ValueError()
            if record.get("Permission") != "Public" or not hmac.compare_digest(
                record["Value"], proof
            ):
                raise InvalidGameCredential("Account-control proof rejected")
            return identity
        except InvalidGameCredential:
            raise
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            raise GameIdentityUnavailable("Invalid game identity response") from None
