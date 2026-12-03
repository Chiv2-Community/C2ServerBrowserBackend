# API contract and generated types

`assets/chiv2-server-browser-api.yaml` is the authoritative contract for this
repository's HTTP API.

- Define every API route, method, parameter, request/response header, request
  body, response body, status code, and error response in OpenAPI before use.
  Include requiredness, defaults, constraints, and status-specific differences.
- Generate typed models and bindings for the complete contract in Python and
  Rust. Every operation must expose typed request, body, and header structures,
  including response headers on success and HTTP errors. Keep HTTP metadata
  separate from JSON body models.
- Use generated routes, interfaces, clients, and models in application code.
  Do not bypass them with handwritten routes, raw header lookups, string-keyed
  dictionaries, untyped JSON, or manual request/response construction.
- Raw wire access inside generated transport codecs is permitted only to decode
  or encode the declared typed contract. Retaining raw metadata for diagnostics
  does not authorize application logic to bypass typed fields.
- If generation cannot represent a declared API feature, extend the generator
  and templates. Do not omit the feature, weaken its types, or add a handwritten
  fallback around the contract.

## Narrow exceptions

- Intermediary-owned metadata, such as trusted proxy forwarding headers, may
  require direct access at the transport boundary. Preserve trust validation;
  do not treat proxy-supplied values as trusted application fields.
- For external systems, use their published specification and generated typed
  bindings when available. Handwritten access is permitted only when no usable
  specification exists or the integration has a genuinely minimal surface.
- Keep exceptions in small boundary adapters with typed inputs/outputs,
  validation, and focused tests. Document the owner, reason, and exact scope
  beside the adapter. Convenience or missing generator support is not an
  exception for this repository's API.

## Unit tests

Keep each unit test simple and focused on one feature or behavior. Use
parameterized cases when several inputs and expected outputs exercise the
same behavior; keep distinct behaviors in separate tests.

In Rust source files that contain production code, put `#[cfg(test)]` test
modules at the bottom, after the production items.

## Changing the contract

1. Update OpenAPI and, where needed, generator sources/templates under
   `sdk/python/server-browser-codegen`.
2. Run `uv run --locked server-browser-codegen`. Never hand-edit generated files.
3. Update consumers to use the generated types. Test wire decoding/encoding,
   header multiplicity and defaults, status-specific headers, and error paths.
   Preserve fail-closed authentication behavior.
4. Run `uv run --locked server-browser-codegen --check`, `uv run --locked mypy`,
   relevant Python tests, and `uv run --locked python scripts/check_rust.py`.
   Do not regenerate concurrently with tests/builds consuming generated files.
