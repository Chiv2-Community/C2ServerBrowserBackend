# steamio ticket cleanup validation

Live validation on 2026-12-01 supports own-ticket cancellation and preserving
affected app IDs when removing an app's last ticket. An empty app-ID list did
not cancel the ticket in the tested flow.

## Versions and scope

- Live-tested fork: [`ef9e9e57527af845efbc99167e542a673588cc92`](https://github.com/Jacoby6000/steam.py/tree/ef9e9e57527af845efbc99167e542a673588cc92).
- Upstream base: [`be70d6b7738eabdab3ba74969ddc36920cdf6cc1`](https://github.com/Gobot1234/steam.py/tree/be70d6b7738eabdab3ba74969ddc36920cdf6cc1).
- Steam app `1824220`; PlayFab title `EBF8D`.
- One QR-approved user account; no stored desktop credentials were extracted.
- Native receiver: an anonymous Steam game-server API instance, bound to
  loopback with advertising disabled. It did not depend on the desktop login.
- Separate Steam connections and fresh tickets for each of four cases. Each
  case kept its issuer connection and app context open during removal checks.
- Social intents and forced session kicks disabled.

## Controlled procedure

For each consumer, compare two removal messages:

1. Create and register a ticket. Confirm acceptance before testing removal.
2. Remove it from the local dictionary without sending anything. Check again.
   This emulates the original own-ticket early return.
3. In the empty-list case, call `send_auth_list()` after local removal, producing
   `app_ids=[]`, `tickets=[]`.
4. Check the consumer after the call's eight-second acknowledgement deadline.
   If cancellation was not observed, send `app_ids=[1824220]`, `tickets=[]`
   on the same connection and check again.
5. In a separate explicit-app case, call the patched `ticket.deactivate()`.
   This sends `app_ids=[1824220]`, `tickets=[]`.
6. Trace outgoing presence messages and verify that the issuer connection is
   unchanged. Do not exit the app context until the checks finish.

PlayFab checks used `Client/LoginWithSteam`, `CreateAccount=false`, and
`TicketIsServiceSpecific=false`. Existing sessions were checked with read-only
`Client/GetUserData` calls.

The native receiver used `BeginAuthSession`. A successful immediate return alone
was insufficient: the baseline required a successful
`ValidateAuthTicketResponse_t` callback too. `EndAuthSession` was not called
before cancellation checks. Subsequent callbacks were observed for eight seconds.

## Results

| Operation | PlayFab consumer | Native Steam receiver |
| --- | --- | --- |
| Active-ticket baseline | Accepted | Begin result `0`, validation response `0` |
| Local deletion only | Still accepted | No cancellation callback observed |
| Empty app IDs and empty tickets | Still accepted, including another check five seconds later | No cancellation callback observed |
| Same empty ticket list with explicit app ID, after the empty-list case | Rejected, HTTP 400 / error `1010` | Cancellation response `6` |
| Explicit app ID in a fresh case | Rejected immediately and after five seconds | Cancellation response `6` |
| Fresh ticket after explicit cancellation, on the same issuer connection | Accepted | Begin result `0`, validation response `0` |

Both empty-app-ID calls exceeded the acknowledgement deadline. Both explicit
fallback calls and both fresh-case patched deactivations were acknowledged.

During removal checks:

- The issuer's Steam connection remained unchanged and open.
- No presence-change message was sent; the last submitted app list remained
  `[1824220]`.
- Native receivers remained logged on.
- Existing PlayFab sessions remained usable after ticket cancellation.
- No issuer callback-handler exception was recorded.

Only afterward did context cleanup send an empty app-presence list. The temporary
test login token was revoked; account tokens and tickets were not saved.

## Explanation for upstream

The original implementation removed tickets locally, then returned early for
the current user's ticket. Removing that early return alone would still compute
app IDs only from remaining tickets. When the last ticket is removed, that
produces an empty app-ID list.

We reproduced that empty-list flow today: the auth-list wait timed out, PlayFab
continued accepting the ticket, and a native authentication receiver observed no
cancellation. Sending the affected app ID with no remaining tickets then caused
both PlayFab rejection and a native cancellation callback, without leaving app
presence or disconnecting the issuer.

This is a plausible source-level explanation for the original "can't deactivate
our own ticket?" observation. It does not establish the author's historical
intent or prove what Steam's backend did in 2023.

Shutdown had a separate confirmed defect: it cleared the ticket dictionary and
called a variadic deactivation method with no arguments, triggering its
assertion before transport cleanup. The fix passes a snapshot of the tickets,
skips deactivation when there are none, and guarantees the remaining cleanup.

## Regression tests and limits

`tests/unit/test_ticket_cleanup.py` follows the library's pytest conventions.
It covers the last-ticket wire payload, mixed own/foreign batches in either
order, own/foreign authentication callbacks, late callbacks after replacement,
shutdown ordering, and cleanup after errors or cancellation.

The live matrix covers one account, one app, and one native receiver at a time.
Mixed-user/multi-app removal is unit-tested, not live-validated. No claim is made
about every Steam protocol variant, historical backend behavior, or long-term
refresh-token operation.

The probes submitted the underlying ticket buffer. `bytes(ticket)` was rejected
by PlayFab; adapting that representation belongs in the backend integration.
The library's serialization was not changed for these tests.

## Sources

- [Original workaround commit, `52afedf6`](https://github.com/Gobot1234/steam.py/commit/52afedf69187db2af6b8d8f69c8a82cc5bd43216).
- [Valve authentication lifecycle](https://partner.steamgames.com/doc/features/auth#client_to_client):
  cancellation can precede the receiver's `EndAuthSession`, causing a cancellation callback.
- [CancelAuthTicket](https://partner.steamgames.com/doc/api/ISteamUser#CancelAuthTicket).
- [Native authentication responses](https://partner.steamgames.com/doc/api/steam_api#EAuthSessionResponse):
  `0` is `OK`; `6` is `AuthTicketCanceled`.
