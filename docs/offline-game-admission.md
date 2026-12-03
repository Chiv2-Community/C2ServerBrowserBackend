# Offline game admission

See the [authentication sequence](unchained-authentication.md) for the shared
Steam/Epic account-control flow and host trust boundary.

By default, the client proves PlayFab control through a short-lived public commitment.
Its reusable PlayFab session goes only to PlayFab. An independently provisioned
backend verifier reads the commitment directly from PlayFab.
Explicit [isolated offline mode](#isolated-tests-without-playfab) instead signs
self-claimed identities without PlayFab verification.

## Endpoints

- `POST /api/v1/auth/challenge`: begin an account-control challenge.
- `POST /api/v1/auth/token`: complete the challenge and get a signed join ticket.
- `GET /api/v1/auth/jwks.json`: fetch public admission verification keys.

The former `/api/v1/game-join-challenges`, `/api/v1/game-admissions`, and
`/api/v1/game-join-jwks.json` routes are removed. Upgrade clients and hosts together.

## Signed admissions

The backend issues a version-2 RS256 JWT:

- `typ=unchained-game-join+jwt`, `purpose=unchained.game-join`.
- Exact configured issuer and `aud=urn:unchained:server:<registration UUID>`.
- Canonical PlayFab ID in `sub`, verified by default or self-claimed in isolated
  offline mode; no EOS or storefront claims.
- `iat=nbf`, maximum 60-second lifetime, random UUID `jti`.

Hosts verify cached JWKS, claims, registration lease and replay state locally.
Early `verify` checks do not consume a token; native completion must still call
`consume` atomically. Replay state contains only `jti` and expiry, not raw JWTs.
Keep it through lease pause/renewal and key rotation. Never restore registration
UUIDs across host restarts.

## Configuration

- `GAME_JOIN_VERIFIER_SESSION_TICKET`: the independent verifier's own PlayFab
  session. Never provision it from a joining player's credential.
- `--game-join-audience URL`: the exact configured browser-backend URL.

For automatic acquisition and renewal instead of a static session ticket, see
[verifier sessions](verifier-sessions.md). The default headless QR login saves
the approved account's PlayFab ID. The native provider requires a signed-in
Steam client, a Steamworks library, and an explicitly configured PlayFab ID.

No `EOS_CONNECT_*`, `GAME_ACCOUNT_*` or `GAME_JOIN_TICKET_DATABASE` settings are
used. Version 1 is not accepted by the updated verifier; upgrade hosts and
clients together.

Admission signing keys are generated in memory on every backend process start.
No admission keyring file needs provisioning or survives a restart. The JWKS
endpoint always publishes that process's current public key. Keep one worker;
separate workers have separate keys and registrations.

Hosts must fetch JWKS after every registration/re-registration, before enabling
admission. Periodic refreshes retain replay state. A restart invalidates old
registrations and keys, so hosts must re-register and clients obtain fresh tokens.

## State and privacy

The backend retains bounded pending account-control challenges, rate-limit
state and the existing live registry. It does not retain issued JWTs or player
provider tokens and has no account/ticket SQLite storage. Signing keys and the
operator's independent verifier session remain necessary service credentials in
verified mode; isolated offline mode needs no verifier session.

Run one registry/service graph per process. Restart invalidates pending
challenges and registrations. Multi-worker scaling requires shared routing/state;
do not assume separate in-memory registries coordinate.

Do not log request bodies, proof secrets or JWTs. PlayFab IDs and IP addresses
still need an appropriate operational privacy policy.

Opaque issuance/redemption endpoints have been deleted. Hosts do not call
the backend to redeem signed admissions.

## Isolated tests without PlayFab

For a local backend using the default port:

```sh
./run.sh --admission-mode self-signed --game-join-audience http://127.0.0.1:8080
```

Use the same issuer URL in the test client and host. The backend signs admissions
for **self-claimed** account IDs. Use an isolated
issuer and hosts; never configure public hosts to trust this issuer. Challenge
binding, signing, expiry, and host replay checks still apply. No verifier session
or QR login is needed. `--admission-mode disabled` disables issuance.

Responses advertise `X-PlayFab-Validation: enabled|disabled`. The Rust SDK uses
the successful challenge response for that join only. Only a single `disabled`
value skips player credentials, proof publication, and cleanup. Missing or
ambiguous headers require verification.
