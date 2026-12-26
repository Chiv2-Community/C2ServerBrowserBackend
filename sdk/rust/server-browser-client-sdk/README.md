# Rust server browser client SDK

Handwritten lifecycle logic over `server-browser-client` protocol bindings.
Generation does not modify this crate. There is no Python lifecycle SDK yet.

`POST /api/v1/servers` lists servers by default (`unlisted: false`). Use
`HttpTransport::unlisted()` to send `unlisted: true` for direct joins only.
Upgrade the backend first. Older backends ignore the field and list the server.

```rust,no_run
use server_browser_client_sdk::{
    models::{Chivalry2Ports, ServerRegistrationRequest},
    HttpTransport, Policy, Registration, RegistrationControl,
};

# async fn example() -> Result<(), Box<dyn std::error::Error>> {
let request = ServerRegistrationRequest::new(
    Chivalry2Ports::new(7777, 7778, 7779),
    "My server".into(), "Community server".into(), "map".into(), 0, 32,
);
let transport = HttpTransport::new("https://browser.example", None)?;
let mut registration = Registration::new(transport, request, Policy::default())?;
let control = RegistrationControl::default();
let worker_control = control.clone();
let worker = tokio::spawn(async move {
    let result = registration.run(&worker_control, |event| println!("{event:?}")).await;
    // run cleans up on cancellation; explicitly clean up after an error.
    let cleanup = registration.stop().await;
    result.and(cleanup)
});
// Publish live metadata with control.publish(UpdateRegisteredServer { ... }).
// On application shutdown:
control.cancel();
worker.await??;
# Ok(())
# }
```

Applications collect game state and choose addresses/ports. The SDK serializes
registration, coalesced updates, heartbeats and deletion. It starts no hidden
threads or runtimes. Call this example from an application-owned Tokio runtime
with time and I/O enabled. Use `run` in a caller-owned task or await `poll` and
honor `next_delay`. `RegistrationTransport` returns `Send` futures; the monotonic
`Clock` remains injectable. A manager is spawnable when its transport and clock
are `Send`. Synchronous control methods only hold brief metadata mutexes.

## Lifecycle policy

- Renew before the server lease deadline, at most every 30 seconds by default.
  Scheduling uses the difference between server timestamps and monotonic local
  time, not the client's wall clock.
- Metadata updates also renew the lease; no separate heartbeat is needed while
  updates succeed before the deadline. Each poll makes at most one request.
- Retry known-registration failures with bounded exponential backoff. Metadata
  changes do not bypass backoff. Defaults: 10–300 seconds, stop on the eighth
  consecutive failure; success resets the count. For registration and heartbeat
  `429` responses with a valid `Retry-After` delay in seconds, wait that long plus
  1–1000 ms of random jitter instead. Without a valid delay, use normal backoff.
- A 404 discards the old identity and permits re-registration. Other 4xx responses
  halt, except 429, which retries. In particular, 403 does not silently re-register.
- Keep the known identity after an ambiguous heartbeat/update, even beyond its
  last known deadline. The server may have renewed it before losing the response.
- Never automatically retry an ambiguous registration (network, decoding or 5xx
  failure). It may have succeeded. `RegistrationUncertain` requires operator
  recovery; do not repeatedly construct replacement managers. The protocol has
  no registration idempotency/recovery operation yet.
- `cancel` wakes waits; an in-flight request must finish or time out first.
  `stop` attempts deletion once. No network work occurs in `Drop`; failed cleanup
  leaves expiry to the server. `run` errors require explicit `stop`.
- Dropping an in-flight registration future also leaves `RegistrationUncertain`;
  no blind retry is allowed. Dropping an update/heartbeat retains the known ID,
  last confirmed metadata and deadline. Dropping cleanup after it starts still
  consumes its one attempt. Dropping a never-polled future has no effect.

The default transport disables redirects and bounds requests to ten seconds.
It honors reqwest proxy settings; an optional source IP binds outgoing requests.
Use HTTPS outside loopback tests. Injected configurations own their timeout,
redirect and proxy policy. Do not log generated errors/configurations: they can
contain credentials. Lifecycle events/errors and manager Debug output omit keys
and response bodies. Custom transports must preserve that secrecy boundary.

Immutable registration metadata changes require stopping and constructing a new
manager. This SDK does not implement game hooks, discovery,
credential persistence, or authorization rules.

## Tests

```sh
cargo test --locked --manifest-path sdk/rust/Cargo.toml -p server-browser-client-sdk
uv run pytest -q src/test/server_browser_backend/test_sdk_e2e.py
```

The Python harness executes the otherwise ignored Rust integration test against
the actual backend over IPv4/IPv6 loopback, with ordinary and diagnostic listings.
## Game identity admission

Opaque issuance/redemption is retired; no ticket store or online redemption
helper remains.
Legacy Matchmake tickets are not game proof.

For signed admissions, use `admission::AdmissionVerifier` with the trusted backend
issuer and a fresh registration UUID. Install JWKS snapshots outside login with
`replace_keys`; `verify` validates without consuming for early ban checks, and
`consume` revalidates and consumes synchronously without I/O. Version 2 attests
only the `PlayFab` ID in `sub`; version 1 and storefront claims are not accepted.
Share one verifier across login paths. Key refreshes retain replay state; missing,
unknown or stale keys and exhausted replay capacity fail closed. Never restore
the old registration UUID or reset replay state within a live registration.
Replay state retains random `jti` values and expiry, not raw JWTs.

`playfab::issue_admission` owns account confirmation, random challenge secrets,
commitment publication, issuance, and best-effort cleanup. Player sessions go only
to the fixed title's HTTPS endpoint, never the browser backend. Let the bounded
future finish even if native travel is cancelled; do not log its admission.

`admission_lease::AdmissionLease` owns registration lease gating and verifier
lifetime. Publish only confirmed registration state; install a fresh JWKS snapshot
on each registration. Pause on registration loss without clearing replay state.

The plugin supplies its local session, prepares native travel options, compares
the claimed account with verified `sub`, and guards native identity setters.
Use `Registration::new_with_admissions` to bind admission to accepted SDK lease
state. Every registration fetches JWKS before publishing trust. The `run` driver
also refreshes keys periodically. A failed refresh leaves the last snapshot
usable only while it is fresh and the lease is live; a new registration without
keys rejects all admissions. A successful `{"keys":[]}` revokes all keys
immediately. Registration failure, shutdown, or cancellation pauses admission.
See the [authentication scheme](../../../docs/unchained-authentication.md) for
ticket and host requirements, and [server setup](../../../docs/server-setup.md)
for verifier configuration.
