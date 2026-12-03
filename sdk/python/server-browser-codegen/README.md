# Server browser code generation

Development-only uv workspace project. It owns the pinned OpenAPI Generator
toolchain, generation CLI, configuration, templates, and generation tests.
Runtime SDK packages and the backend do not depend on it.

From the repository root:

```bash
uv sync --all-packages
uv run server-browser-codegen
uv run server-browser-codegen --check
uv run server-browser-codegen --language rust --check
```

The installed wheel also supports
`python -m server_browser_codegen --root /path/to/repository --check` from outside
the checkout. Generation requires Java 11 or newer; building and installing this
tool's wheel does not. The tool bundles its configuration and templates, not a
second copy of the authoritative OpenAPI contract.

## Ownership

All templates live under `src/server_browser_codegen/templates/`:

| Directory | Output owner |
| --- | --- |
| `models/` | `server_browser_models` models, exports, and model runtime |
| `client/` | `server_browser_client` typed clients, exports, and HTTPX runtime |
| `server/` | `server_browser_server` abstract interfaces, exports, and context/response types |
| `fastapi/` | `server_browser_fastapi` routers, exports, and HTTP runtime |
| `rust/models/` | Rust model crate, manifest, and `anyOf` decoding |
| `rust/client/` | Rust client crate manifest, external-model exports, and response decoding |
| `rust/reqwest/` | Rust operation entry point, shared errors, and HTTP configuration |

`config.yaml` maps supporting templates to their explicit generated output paths.
OpenAPI Generator requires three entry-point filenames (`model.mustache`,
`base_api.mustache`, `api.mustache`) at its template root. The CLI creates aliases
only in a temporary staging directory; source templates stay with their owners.
No top-level template forwarding files are needed in the repository.
Each language stages only its own templates. Python package preparation creates
`py.typed` markers directly; they do not need a template.

Rust's model and operation templates are checked-in, repository-owned copies;
generation does not extract or rewrite template source from the generator JAR.
See [Rust template provenance](src/server_browser_codegen/templates/rust/UPSTREAM.md)
for the upstream version, source hashes, license, local changes, and update policy.

Edit the authoritative contract in `assets/chiv2-server-browser-api.yaml` for
API changes. Edit this project's templates for generation behavior. Never edit
generated SDK sources. `--check` generates into temporary storage and compares
all Python and Rust output packages without modifying them. Use `--language python`
or `--language rust` to select one language; the default is `all`. Python outputs
live in `sdk/python/`; Rust outputs live in `sdk/rust/` and contain only models
and clients. Handwritten tests/examples are outside generated `src/` directories.
The separate Rust `server-browser-client-sdk` crate is handwritten and is never
an output of generation.

## Response headers

`headers.py` derives shared Python/Rust header structures from each operation's
status-specific declarations. Python server responses accept these structures,
not wire-name mappings. The generated renderer validates operation, status,
scalar types, enums, and header values before encoding.

Each language resolves immutable header IR once and annotates a separate copy
of the contract. Header declarations use bundled `.template` files rendered by
stdlib `string.Template`; transport templates use OpenAPI Generator's Mustache.
Python runtime descriptors and decoding return types do not use `Any`.

Rust success aliases use `apis::ApiResponse<B, H>` without changing their fields.
Header decoder callbacks return borrowed `Vec<&str>`; duplicate and invalid
values remain fail-closed. String/enum decoding uses Serde's string deserializer.
Numeric/boolean values and schema defaults still use JSON parsing.
Integer defaults for `number` headers must be in `[-2**53, 2**53]`, the
contiguous range of exactly representable binary64 integers.
Admission success headers share the `NoStore` enum (`no-store` on the wire).

Operation IDs and normalized field names use `[a-z][a-z0-9_]*` and exclude
language keywords. Schema names use `[A-Za-z][A-Za-z0-9_]*`; header type
names must stay distinct from model exports ignoring case and underscores.

The standalone Rust header test copies `tests/fixtures/headers/Cargo.toml` and
`Cargo.lock` into scratch storage and runs `cargo test --locked`. Cold caches
may fetch the locked dependencies; tests do not resolve a fresh dependency set.

`x-framework-response-headers` declares process-wide metadata for framework
responses without inventing business routes. Operation responses explicitly
merge the same declarations. It generates `FrameworkResponseHeaders` and uses
the shared encoder; the ASGI helper replaces duplicate values case-insensitively.
The outer application wrapper applies it to successes, errors, automatic OPTIONS,
unmatched routes, and unhandled 500s.
