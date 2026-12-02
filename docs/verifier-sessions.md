# Automatic verifier sessions

The backend can acquire and replace its independent PlayFab verifier session
through a signed-in local Steam client. Joining players never supply this session.
This is separate from the Rust SDK's player/host admission lifecycle.

## Configuration

Choose one Steam provider below. Both use the existing single-flight session
renewal manager; neither handles joining-player Steam sessions.

### Headless steamio provider

The dependency comes from
[`Jacoby6000/steam.py`, `fix/verifier-security`](https://github.com/Jacoby6000/steam.py/tree/fix/verifier-security).
`pyproject.toml` and `uv.lock` pin commit `1b11de746005f2d262fd4d4cc5a89a1bc92f3daa`, combining
credential-log redaction, ticket cleanup, bounded multi-message decompression,
and maintained dependencies. Python 3.11+ is required; the image uses 3.12.

Provision a dedicated Steam account's refresh token through a separate trusted
bootstrap. This backend does not extract desktop credentials or perform password
login. Store the token alone in a regular file owned by the backend user, mode
`0600`; mount that file read-only in containers. Do not commit it or put it in
command arguments.

```sh
GAME_JOIN_AUDIENCE=https://browser.example
GAME_JOIN_VERIFIER_STEAM_REFRESH_TOKEN_FILE=/run/secrets/verifier-steam-refresh-token
GAME_JOIN_VERIFIER_PLAYFAB_ID=<dedicated-verifier-playfab-id>
GAME_JOIN_VERIFIER_REFRESH_SECONDS=3600
```

Remove `GAME_JOIN_VERIFIER_STEAM_LIBRARY` and any static session setting. Check
acquisition without printing the credential:

```sh
uv run python -m server_browser_backend.auth.steamio_login /run/secrets/verifier-steam-refresh-token
```

The backend's PlayFab adapter removes steamio's extra four-byte serialization
prefix before exchanging the ticket. The library's serialization is unchanged.
Live probes accepted this underlying ticket buffer and rejected the prefixed
form. The probes used `TicketIsServiceSpecific=false`, not the service-specific
ticket used by the native provider. The complete unattended provider still needs
deployment validation; the encoding change has only been tested offline.

The live probes validated ticket cancellation, existing PlayFab-session reads
after cancellation, and replacement tickets on the same Steam connection. See
[ticket cleanup validation](steamio-ticket-cleanup-validation.md) for controls,
results, and limits. Unattended deployment and refresh-token rotation remain
untested. Token expiry, revocation, or Steam Guard intervention requires
reprovisioning. No interactive prompt is permitted in the helper.

Each acquisition connects to Steam, activates the app ticket, exchanges it for a
PlayFab session with `CreateAccount=false`, revokes the ticket and closes Steam.
The helper has a 30-second process deadline and discards all diagnostics.

### Native Steam provider

Use a dedicated Steam account already linked to Chivalry 2's PlayFab title.
Sign that account into Steam on the backend machine.

First check acquisition and obtain the verifier's PlayFab ID without printing
its session credential:

```sh
uv run python -m server_browser_backend.auth.steam_login /absolute/path/to/libsteam_api.so
```

Then configure:

```sh
GAME_JOIN_AUDIENCE=https://browser.example
GAME_JOIN_VERIFIER_STEAM_LIBRARY=/absolute/path/to/libsteam_api.so
GAME_JOIN_VERIFIER_PLAYFAB_ID=<dedicated-verifier-playfab-id>
GAME_JOIN_VERIFIER_REFRESH_SECONDS=3600
```

- Supply a trusted Steamworks redistributable yourself; it is not bundled or
  downloaded by the backend. The tested Linux library comes from
  `steamworks-sys` 0.13.0 and exports `SteamAPI_InitFlat` and `SteamAPI_SteamUser_v023`.
- The Steam client must be online and able to initialize App ID `1824220`.
  A container needs access to the account's Steam client/IPC environment.
  This is not a standalone anonymous or SteamCMD login.
- The required PlayFab ID pins the verifier account. Switching the local Steam
  user cannot silently change which account the backend uses.
- Remove `GAME_JOIN_VERIFIER_SESSION_TICKET` when enabling managed login.
  Configuring both sources, or only half of the library/ID pair, fails startup.
- Refresh interval: 60–21,600 seconds, default 3,600.
- The existing static-ticket option remains available, but cannot renew itself.

## Lifecycle

Login is lazy: the first verification acquires a session; the first verification
after the refresh interval replaces it. Idle services do not perform logins.
Concurrent verification requests share one acquisition.

Each acquisition runs native Steam code in a child process bounded to 30 seconds:

1. Request `GetAuthTicketForWebApi("AzurePlayFab")` and wait for its callback.
2. Call `Client/LoginWithSteam` with `TicketIsServiceSpecific=true` and
   `CreateAccount=false`. No account is created or linked.
3. Validate the returned session and pinned account.
4. Cancel the temporary Steam ticket and shut down the native helper.

Sessions remain in backend memory. Credentials do not enter command arguments or
files, and helper diagnostics are discarded. The check command prints only the
account ID and success flag. Its internal `--session-pipe` mode is exclusively
for the backend's private child pipe; do not invoke that mode in a terminal.

A failed scheduled refresh retains the previous ticket, with a 30-second login
cooldown. PlayFab must still accept that ticket on every read. Explicit legacy
session errors (`NotAuthenticated/1074`, `InvalidSessionTicket/1100`) discard it,
re-login, and retry the read once. A second rejection discards the replacement
and starts the cooldown. Title-policy errors, bans, throttling and network failures
do not trigger reactive re-login.

Failure remains HTTP 503 through the existing admission error handling; it never
authenticates a player. Steam sign-out, Steam Guard intervention, revoked game
access and provider outages still require recovery. Automatic PlayFab renewal
does not make the upstream Steam account immortal.

## Investigation and live evidence

On 2026-12-01, against title `EBF8D`:

- Custom ID, username/password, Android-device and OpenID login probes returned
  `NotAuthorizedByTitle/1191`. No accounts were created or linked.
- Service-specific Steam login succeeded against an existing account.
- Re-login returned a different PlayFab session for the same account.
- `Client/GetUserData` succeeded after temporary Steam-ticket cancellation and
  native-helper shutdown.
- The managed provider successfully re-logged in on its refresh path and recovered
  after an intentionally invalid cached PlayFab session received HTTP 401.
- No proof data was written and no session credential was saved.

Tests used the operator-authorized local Steam account, not a production verifier
deployment. Natural session expiry over hours/days and unattended Steam account
recovery have not been tested. Epic login is not implemented or claimed validated.

The tested library SHA-256 is
`ec4797f76a206eb0af627af0f0788eb5a2eabf5dee38ee0a6affbaa44a645f4e`.

## References

- [LoginWithSteam](https://learn.microsoft.com/en-us/rest/api/playfab/client/authentication/login-with-steam?view=playfab-rest):
  service-specific ticket flag and login response.
- [GetEntityToken](https://learn.microsoft.com/en-us/rest/api/playfab/authentication/authentication/get-entity-token?view=playfab-rest):
  refreshes entity tokens, not the legacy `SessionTicket` needed by `Client/GetUserData`.
- [Global errors](https://learn.microsoft.com/en-us/xbox/playfab/api-references/global-api-method-error-codes):
  distinguish session rejection from policy and dependency failures.
- [Steam ticket API](https://partner.steamgames.com/doc/api/ISteamUser#GetAuthTicketForWebApi):
  asynchronous ticket acquisition and cancellation.
