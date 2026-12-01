# Game account authorization

Signed admissions attest only control of the PlayFab account named by `sub`.
EOS proofs, Steam linkage checks, first-use account pins and mismatch auditing
have been removed. No account database or HMAC storage key is required.

This does not establish storefront identity, account linkage or game ownership.
Hosts must authorize players and apply bans using the verified PlayFab ID.
Client-supplied storefront/network IDs must not grant privileges.

Old account databases and keys are not opened, migrated or deleted automatically.
Operators should retire retained test/deployment copies under their data policy.
The historical annals describe the superseded pinning design.
