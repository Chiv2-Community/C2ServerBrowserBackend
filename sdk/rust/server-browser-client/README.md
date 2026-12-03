# server-browser-client

Generated async HTTP bindings for the backend OpenAPI contract. Use
`server-browser-client-sdk` for registration lifecycle management.

Await every operation from an application-owned Tokio runtime with I/O enabled.
Configuration construction does not create a runtime. Default clients disable
redirects; injected clients retain their caller's policy.

Credentials are explicit operation arguments. Caller-supplied clients own their
timeout, redirect, proxy and source-address policy. Errors can contain response
bodies; do not log them when responses may contain credentials.

Every operation returns an envelope, not a bare body:

```rust,ignore
let response = api_v1_api::get_servers(&configuration).await?;
let servers = response.body.servers;
let policy = response.headers.play_fab_validation;
let raw_headers = response.raw_headers;
```

Header structures live in `server_browser_models`, e.g. `GetServersHeaders`.
`Error::ResponseError(response)` also exposes the operation's typed `.headers`,
`.raw_headers`, `.status`, raw `.content`, and decoded `.entity`.
Header metadata never changes JSON body serialization.

An exact status declaration overrides `default`; header sets are not merged.
Inapplicable fields are `None`. Missing, malformed, or duplicate values use the
schema's explicit default, or `None` without one. A single opaque string preserves
commas; combined policy enum or numeric/boolean values fail schema parsing.
Inspect raw headers to distinguish these cases. Only
`response.headers.play_fab_validation == Some(PlayFabValidation::Disabled)` on a
successful challenge permits skipping verification. Error responses never do.
The default is explicitly `Enabled`, not the first enum variant.

Codegen supports scalar string, signed 64-bit integer, number, boolean, and
string-enum headers through local aliases. Unsupported formats, constraints,
containers, composites, serialization, status ranges, and incompatible header
declarations fail generation. Challenge bodies retain their 65,536-byte bound;
other routes do not inherit it.
