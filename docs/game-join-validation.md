# Game join validation

Use [offline signed admission](offline-game-admission.md).
PlayFab account control is the sole authorization proof. The backend does not
store issued tickets; hosts enforce one-use JWT admission locally.

The older opaque ticket issuance and redemption endpoints have been deleted.
`GAME_JOIN_TICKET_DATABASE` is no longer used. Old database files are not deleted
automatically.
