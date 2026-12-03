"""Process-local game admission signing keys."""

from __future__ import annotations

import time
from ipaddress import ip_address
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import jwt
from jwt.algorithms import RSAAlgorithm
from cryptography.hazmat.primitives.asymmetric import rsa
from server_browser_models.models import GameAdmissionClaims, Jwk, JwksResponse

from server_browser_backend.auth.game_identity import VerifiedGameIdentity

TICKET_SECONDS = 60


def validate_admission_issuer(issuer: str) -> None:
    if not issuer or len(issuer) > 2048 or "\0" in issuer:
        raise ValueError("Invalid game admission issuer")
    parsed = urlsplit(issuer)
    if parsed.scheme == "http":
        try:
            allowed = ip_address(parsed.hostname or "").is_loopback
        except ValueError:
            allowed = False
    else:
        allowed = parsed.scheme == "https"
    if (
        not allowed
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or issuer.endswith("/")
    ):
        raise ValueError("Invalid game admission issuer")


class SigningKeys:
    def __init__(self):
        self._key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self._kid = str(uuid4())

    def get_jwks_response(self) -> JwksResponse:
        public = RSAAlgorithm.to_jwk(self._key.public_key(), as_dict=True)
        return JwksResponse(keys=[Jwk.model_validate({**public, "alg": "RS256", "use": "sig", "kid": self._kid})])

    def issue_game_admission(
        self, *, issuer: str, server_id: str, playfab_id: str
    ) -> tuple[str, int]:
        """Callers must verify account control unless isolated offline mode is explicit."""
        validate_admission_issuer(issuer)
        if str(UUID(server_id)) != server_id:
            raise ValueError("Invalid game admission server ID")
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
