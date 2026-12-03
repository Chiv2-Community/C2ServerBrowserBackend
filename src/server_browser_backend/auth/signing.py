"""Process-local game admission signing keys."""

from __future__ import annotations

import base64
import time
from ipaddress import ip_address
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from server_browser_models.models import GameAdmissionClaims, Jwk, JwksResponse

from server_browser_backend.auth.game_identity import VerifiedGameIdentity

TICKET_SECONDS = 60


def public_jwk(key: rsa.RSAPublicKey, kid: str) -> Jwk:
    numbers = key.public_numbers()

    def encode(value: int) -> str:
        return (
            base64.urlsafe_b64encode(
                value.to_bytes((value.bit_length() + 7) // 8, "big")
            )
            .decode()
            .rstrip("=")
        )

    return Jwk(
        kty="RSA",
        alg="RS256",
        use="sig",
        kid=kid,
        n=encode(numbers.n),
        e=encode(numbers.e),
    )


class SigningKeys:
    def __init__(self):
        self._key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self._kid = str(uuid4())

    def get_jwks_response(self) -> JwksResponse:
        return JwksResponse(keys=[public_jwk(self._key.public_key(), self._kid)])

    def issue_game_admission(
        self, *, issuer: str, server_id: str, playfab_id: str
    ) -> tuple[str, int]:
        """Callers must verify account control unless isolated offline mode is explicit."""
        parsed = urlsplit(issuer)
        try:
            loopback = ip_address(parsed.hostname or "").is_loopback
        except ValueError:
            loopback = False
        if (
            parsed.scheme != "https"
            and not (parsed.scheme == "http" and loopback)
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or issuer.endswith("/")
            or str(UUID(server_id)) != server_id
        ):
            raise ValueError("Invalid verified game admission identity or issuer")
        identity = VerifiedGameIdentity(playfab_id)
        now = int(time.time())
        expires = now + TICKET_SECONDS
        claims = GameAdmissionClaims(
            iss=issuer,
            sub=identity.playfab_id,
            aud=f"urn:unchained:server:{server_id}",
            purpose="unchained.game-join",
            version=2,
            iat=now,
            nbf=now,
            exp=expires,
            jti=str(uuid4()),
        )
        token = jwt.encode(
            claims.model_dump(by_alias=True),
            self._key,
            algorithm="RS256",
            headers={"kid": self._kid, "typ": "unchained-game-join+jwt"},
        )
        return token, expires
