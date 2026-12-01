# Offline game admission

The client proves PlayFab control through a short-lived public commitment.
Its reusable PlayFab session goes only to PlayFab. An independently provisioned
backend verifier reads the commitment directly from PlayFab.

The backend issues a version-2 RS256 JWT:

- `typ=unchained-game-join+jwt`, `purpose=unchained.game-join`.
- Exact configured issuer and `aud=urn:unchained:server:<registration UUID>`.
- Canonical verified PlayFab ID in `sub`; no EOS or storefront claims.
- `iat=nbf`, maximum 60-second lifetime, random UUID `jti`.

Hosts verify cached JWKS, claims, registration lease and replay state locally.
Early `verify` checks do not consume a token; native completion must still call
`consume` atomically. Replay state contains only `jti` and expiry, not raw JWTs.
Keep it through lease pause/renewal and key rotation. Never restore registration
UUIDs across host restarts.

## Configuration

- `GAME_JOIN_SIGNING_KEYRING`: explicitly provisioned private RSA keyring.
- `GAME_JOIN_VERIFIER_SESSION_TICKET`: the independent verifier's own PlayFab
  session. Never provision it from a joining player's credential.
- `GAME_JOIN_AUDIENCE`: the exact configured browser-backend URL.

No `EOS_CONNECT_*`, `GAME_ACCOUNT_*` or `GAME_JOIN_TICKET_DATABASE` settings are
used. Version 1 is not accepted by the updated verifier; upgrade hosts and
clients together.

## State and privacy

The backend retains bounded pending account-control challenges, rate-limit
state and the existing live registry. It does not retain issued JWTs or player
provider tokens and has no account/ticket SQLite storage. Signing keys and the
operator's independent verifier session remain necessary service credentials.

Run one registry/service graph per process. Restart invalidates pending
challenges and registrations. Multi-worker scaling requires shared routing/state;
do not assume separate in-memory registries coordinate.

Do not log request bodies, proof secrets or JWTs. PlayFab IDs and IP addresses
still need an appropriate operational privacy policy.

Opaque issuance/redemption endpoints are retired (HTTP 410). Hosts do not call
the backend to redeem signed admissions.
