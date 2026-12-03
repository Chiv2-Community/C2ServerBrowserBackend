# Unchained authentication

The sequence below describes `--admission-mode verified` (the default) for both
Steam and Epic clients. The authoritative player identity is the PlayFab account
whose control the backend verifies.
Storefront login remains game-managed; it is not an additional admission proof.

In [self-signed mode](offline-game-admission.md#isolated-tests-without-playfab),
the backend still signs the ticket, but its `sub` is a self-claimed account ID.
Use a separate issuer for isolated tests. In `disabled` mode the backend issues no tickets.

## Registration and joining

```mermaid
sequenceDiagram
    autonumber
    participant C as Steam or Epic client
    participant P as PlayFab
    participant B as Browser backend
    participant H as Server host

    C->>P: Game-managed PlayFab login
    P-->>C: PlayFab account ID and local session
    Note over C,P: The player's reusable session goes only to PlayFab

    H->>B: Register server
    B-->>H: Fresh registration UUID and lease
    H->>B: GET /api/v1/auth/jwks.json before admitting players
    B-->>H: This backend process's public key
    loop Background key refresh
        H->>B: GET /api/v1/auth/jwks.json
        B-->>H: Public signing keys
    end

    C->>P: Read account ID using local session
    C->>C: Generate secret S and hash(S)
    C->>B: POST /api/v1/auth/challenge with account, target, origin, hash(S)
    B->>B: Bind bounded challenge to active registration
    B-->>C: Challenge ID and registration UUID
    C->>P: Publish challenge-bound public commitment
    C->>B: POST /api/v1/auth/token with challenge ID and S
    B->>B: Verify challenge lifetime and secret
    B->>P: Read public proof using independent verifier session
    P-->>B: Published account-control proof
    B->>B: Match proof; recheck registration; consume challenge
    B-->>C: Version-2 RS256 admission, valid at most 60 seconds
    C->>P: Remove public proof and confirm cleanup

    C->>H: Native browser or direct-IP join with admission
    H->>H: PreLogin verifies signature, claims and lease without consuming
    H->>H: Login revalidates and atomically consumes jti before native login
    H->>H: Native Login returns PlayerState; assign verified PlayFab ID
    H->>H: Restrict native inactive-state restoration to that account
    H-->>C: Join accepted; authoritative PlayFab ID replicates
    Note over C,H: Client-originated ID changes and provider-token disclosure are blocked
```

Failure to verify the challenge, proof, claims, lease, or player initialization rejects
admission. There is no alternate credential/ticket fallback. Cleanup is attempted
after public proof publication even when issuance fails. The current plugin logs
unconfirmed cleanup but still returns an issued admission; a public commitment
may remain. The commitment is challenge-bound, not a reusable login credential.

## Claims and trust

- `sub`: canonical verified PlayFab ID.
- `iss`: exact configured backend URL.
- `aud`: `urn:unchained:server:<registration UUID>`.
- `purpose`: `unchained.game-join`; `version`: `2`.
- `iat`, `nbf`, `exp`: at most 60 seconds; `jti`: random UUID.
- Network/platform IDs remain native networking metadata, not authorization keys.
  Assigning PlayFab identity does not replace the network ID.
- Account control does not establish game ownership.

## Credentials and state

- Joining-player sessions and storefront credentials stay out of the backend and
  joining host. The backend's verifier session belongs to an independent account.
- The host receives only the short-lived admission. Its replay cache stores
  bounded `jti`/expiry pairs, not JWTs; renewal and key refresh retain that cache.
- The backend retains bounded pending challenges and live registrations, not
  issued admissions, reusable player credentials, or player-account databases.
- Host restarts require fresh registration UUIDs. In-memory service instances do
  not coordinate across workers automatically.
- Every backend restart generates a fresh admission signing key in memory.
  Hosts re-register and fetch JWKS again before admitting players. Periodic key
  refresh does not clear replay state.

See [offline admission](offline-game-admission.md) for provisioning and deployment.
The plugin implementation is reviewed in
[UnchainedPlugin#56](https://github.com/Chiv2-Community/UnchainedPlugin/pull/56);
host-local bans are separate in
[UnchainedPlugin#58](https://github.com/Chiv2-Community/UnchainedPlugin/pull/58).
