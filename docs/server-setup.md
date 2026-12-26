# Server setup

Choose how the backend handles game joins:

| `--admission-mode` | What the backend issues | Verifier session | `--game-join-audience URL` |
| --- | --- | --- | --- |
| `verified` (default) | Signed ticket after PlayFab account-control verification | Required | Required |
| `self-signed` | Signed ticket for a self-claimed ID; isolated tests only | Not needed | Required |
| `disabled` | No join tickets; server listings remain available | Not needed | Not needed |

For `verified`, provision the verifier below. For the other modes, skip to
[starting the backend](#start-the-backend). See the [authentication scheme](unchained-authentication.md)
for the client and host protocol.

## Verifier account

Only `--admission-mode verified` (the default) requires the backend to have its
own PlayFab verifier session. Joining players
never supply this session. Use a dedicated Steam account already linked to
Chivalry 2's PlayFab title; bootstrap never creates or links accounts.

The verifier Steam account must **own Chivalry 2 and have launched it at least
once** before provisioning a verifier session.

### Terminal QR login

Use a private, writable directory owned by the account running the backend.
Stored sessions use POSIX permissions and file locking. Use Linux, WSL with
a Linux filesystem, or [a container](#containers). Run login and the backend
as the same user. From the repository root:

```sh
mkdir -p config
chmod 700 config
export STEAM_SESSION_FILE="$PWD/config/verifier-session.json"
uv run --locked server-browser-login
```

Scan the terminal QR code with Steam Mobile and approve the dedicated account.
The command waits up to five minutes; `--timeout 120` changes that deadline.
Replacement QR challenges are rendered again while approval is pending.

After approval, the command acquires a PlayFab session and atomically writes:

- Steam refresh token. Older files containing a Steam access token are still
  readable; the next successful login or renewal drops it.
- PlayFab session ticket and account ID.
- Session creation time for renewal scheduling.

The file is owned by the process user and has mode `0600`. Nothing is saved
before approval and successful PlayFab exchange. A failed login leaves existing
credentials intact. If two first logins overlap, only one creates the file.

To switch accounts, run the QR command again and approve the new account.
If `GAME_JOIN_VERIFIER_PLAYFAB_ID` is set, update it to the new ID or unset it
for both the command and the backend. Restart the backend after switching:
it caches its session and expected account at startup. An in-flight renewal
cannot overwrite the newly approved credentials.

Keep this file outside source control, logs, and container images. The default
location is `$CONFIG_DIR/verifier-session.json`, or `config/verifier-session.json`
when `CONFIG_DIR` is unset. That default path is excluded from Git and Docker
build contexts; custom paths must also be kept out of build contexts.

## Start the backend

For verified admission, use the same file and substitute your canonical public
backend URL (no trailing slash):

```sh
export STEAM_SESSION_FILE="$PWD/config/verifier-session.json"
./run.sh --game-join-audience https://browser.example
```

Alternatively, run `uv run --locked server-browser --game-join-audience https://browser.example`.

Startup rejects missing, malformed, shared-readable, symlinked, or mismatched
credential files. A fresh saved PlayFab session is reused. On scheduled renewal
or explicit rejection, the backend uses the saved Steam refresh token, pins the
saved PlayFab account, and atomically updates the session file after success.
Mount its directory writable and run bootstrap and server as the same user.

Renewal is single-flight within the backend process. Keep `UVICORN_WORKERS=1`;
registrations, signing keys, and renewal coordination are process-local.
`GAME_JOIN_VERIFIER_REFRESH_SECONDS` defaults to 3,600 and accepts 60–21,600.
Failed refreshes retain the prior session until PlayFab rejects it; retries are
bounded and backed off. No interactive prompt is allowed during server startup
or renewal. Re-run the QR command if Steam revokes the refresh token.

To run only the server browser without PlayFab-backed game admission:

```sh
UVICORN_HOST=127.0.0.1 ./run.sh --admission-mode disabled
```

For a local test that needs signed tickets without PlayFab:

```sh
UVICORN_HOST=127.0.0.1 ./run.sh --admission-mode self-signed --game-join-audience http://127.0.0.1:8080
```

Use the same issuer URL on the test client and host. Never configure public
hosts to trust this issuer. Other command-line arguments are forwarded to Uvicorn.

## Containers

Bootstrap using the same image and configuration volume as the server:

```sh
mkdir -p config
chmod 700 config
docker run --rm -it \
  -e STEAM_SESSION_FILE=/config/verifier-session.json \
  -v "$PWD/config:/config" \
  --entrypoint server-browser-login \
  ghcr.io/chiv2-community/c2serverbrowserbackend:latest
```

Then follow the [Docker server launch example](../README.md#docker) with the same
volume and `STEAM_SESSION_FILE`. Pass `--game-join-audience` after the image name.
Do not mount only the file: atomic replacement and renewal require a writable
directory. No Steam desktop client or native Steamworks library is needed for
QR/headless mode.

## Other credential sources

Existing alternatives remain available, but must not be combined with an explicit
`STEAM_SESSION_FILE`:

- `GAME_JOIN_VERIFIER_SESSION_TICKET`: static PlayFab session; cannot renew.
- `GAME_JOIN_VERIFIER_STEAM_LIBRARY` plus `GAME_JOIN_VERIFIER_PLAYFAB_ID`:
  native Steam provider; requires a signed-in Steam client and an operator-supplied
  Steamworks library.
- `GAME_JOIN_VERIFIER_STEAM_REFRESH_TOKEN_FILE` plus
  `GAME_JOIN_VERIFIER_PLAYFAB_ID`: legacy private raw-token file.

Managed alternatives acquire a session during startup; acquisition failure stops
startup in verified mode.

The audited steamio fork is pinned in `pyproject.toml` and `uv.lock`. PlayFab
ticket adaptation remains in the backend; library serialization is unchanged.
QR provisioning and renewal have offline regression coverage. Complete
unattended deployment, natural long-duration expiry, and Steam account recovery
still require deployment validation.

## Admission bans

Admins can `PUT` or `DELETE` `{"banned_playfab_ids":["ABC123"]}` at
`/api/v1/admin/ban-list` with the `X-CHIV2-SERVER-BROWSER-ADMIN-KEY` header.
IDs are matched case-insensitively. The same request can include `banned_ips`
to update both lists. All entries are validated first, but the files are written
independently. `GET` returns both lists.

The backend keeps IPs in `$CONFIG_DIR/ban_list.txt` and account IDs in
`$CONFIG_DIR/playfab_ban_list.txt`, one per line. A banned source IP or PlayFab ID is rejected
at challenge creation and again at ticket issuance. This does not revoke
tickets already issued or add account checks to legacy matchmaking.

## Request throttling

Each client IP has a separate rolling 60-second budget for each operation:
60 heartbeats, 5 registrations, 5 admission challenges, and 5 admission token
requests. Attempts count even if the request body or credentials are invalid.
Rate-limited responses return `429` and `Retry-After` in seconds. Existing
registration and admission capacity limits still apply.

Servers behind the same public IP share the heartbeat and registration budgets.
Limits apply per backend process, not across replicas. Client IPs use the
existing trusted-proxy configuration. Other endpoints have no request throttle.
