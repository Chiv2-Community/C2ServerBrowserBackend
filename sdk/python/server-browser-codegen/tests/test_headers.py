"""Route metadata is independent of response bodies and enum ordering."""
import sys
import subprocess
import shutil
from dataclasses import FrozenInstanceError
from copy import deepcopy
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import yaml

from server_browser_codegen import generation, rust
from server_browser_codegen.headers import metadata, python_source, rust_source
from server_browser_models.models import PlayFabValidation
from server_browser_client.runtime import decode_response


def varied_spec():
    return {
        "paths": {
            "/one": {"get": {"operationId": "one", "responses": {
                "200": {"$ref": "#/components/responses/Alias"},
                "204": {"description": "empty"},
                "400": {"headers": {"X-Count": {"schema": {"type": "integer"}}}},
                "default": {"headers": {"X-Retry": {"schema": {"type": "boolean", "default": True}}}},
            }}},
            "/two": {"post": {"operationId": "two", "responses": {
                "201": {"headers": {
                    "X-Ratio": {"schema": {"type": "number"}},
                    "X-Scale": {"schema": {"type": "number", "default": 2}},
                    "ETag": {"schema": {"type": "string"}},
                    "Cache-Control": {"schema": {"type": "string"}},
                    "X-Mode": {"schema": {"type": "string", "enum": ["off", "on, active"], "default": "on, active"}},
                }},
            }}},
        },
        "components": {
            "responses": {
                "Alias": {"$ref": "#/components/responses/Success"},
                "Success": {"headers": {"X-Policy": {"$ref": "#/components/headers/Alias"}}},
            },
            "headers": {
                "Alias": {"$ref": "#/components/headers/Policy"},
                "Policy": {"schema": {"$ref": "#/components/schemas/Alias"}},
            },
            "schemas": {
                "Alias": {"$ref": "#/components/schemas/PlayFabValidation"},
                "PlayFabValidation": {"type": "string", "enum": ["disabled", "enabled"], "default": "enabled"},
            },
        },
    }


def test_varied_routes_statuses_and_aliases(monkeypatch):
    spec = varied_spec()
    module = ModuleType("server_browser_models.test_headers")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(python_source(spec), module.__dict__)
    raw = httpx.Headers({"X-Policy": "disabled", "X-Count": "42", "X-Retry": "true"})
    success = module.decode("one", 200, raw.get_list)
    assert success.policy == PlayFabValidation.DISABLED
    assert success.count is None and success.retry is None
    assert module.decode("one", 204, raw.get_list) == module.OneHeaders()
    error = module.decode("one", 400, raw.get_list)
    assert error.count == 42 and error.policy is None and error.retry is None
    assert module.decode("one", 503, raw.get_list).retry is True
    other = module.decode("two", 201, httpx.Headers({"X-Ratio": "1.5", "ETag": "abc"}).get_list)
    assert other.ratio == 1.5 and other.etag == "abc"
    assert module.encode(other, 201)["x-mode"] == "on, active"
    assert not hasattr(other, "policy")
    opaque = httpx.Headers({"ETag": '"abc,def"', "Cache-Control": "public, max-age=60", "X-Ratio": "1,2"})
    parsed = module.decode("two", 201, opaque.get_list)
    assert parsed.etag == '"abc,def"'
    assert parsed.cache_control == "public, max-age=60"
    assert parsed.ratio is None
    duplicated = httpx.Headers([("ETag", "abc"), ("ETag", "def")])
    assert module.decode("two", 201, duplicated.get_list).etag is None
    for values in (["disabled,enabled"], ["disabled", "disabled"], ["disabled", "enabled"]):
        raw_policy = httpx.Headers([("X-Policy", value) for value in values])
        assert module.decode("one", 200, raw_policy.get_list).policy == PlayFabValidation.ENABLED
    assert module.decode("one", 400, httpx.Headers({"X-Count": "1,2"}).get_list).count is None
    for token, expected in [("false", False), (" false", True), ("false\t", True), ("true,false", True)]:
        assert module.decode("one", 503, httpx.Headers({"X-Retry": token}).get_list).retry is expected
    assert python_source(spec) == python_source(spec)
    rust = rust_source(spec)
    assert rust == rust_source(spec)
    assert "pub count: Option<i64>" in rust
    assert "pub retry: Option<bool>" in rust
    assert "pub ratio: Option<f64>" in rust
    assert "pub policy: Option<crate::PlayFabValidation>" in rust
    assert "status != 200 && status != 204 && status != 400" in rust


def test_header_ir_is_immutable_and_rendering_preserves_contract():
    spec = varied_spec()
    original = deepcopy(spec)
    routes = metadata(spec)
    with pytest.raises(FrozenInstanceError):
        routes[0].name = "Changed"
    with pytest.raises(FrozenInstanceError):
        routes[0].fields[0].wire = "changed"
    assert python_source(spec, routes) == python_source(spec)
    assert rust_source(spec, routes) == rust_source(spec)
    assert spec == original
    assert routes == metadata(spec)
    assert "pub enum TwoHeadersMode" in rust_source(spec, routes)


@pytest.mark.parametrize("emit", [python_source, rust_source])
def test_unverified_enum_reference_rejected(emit):
    spec = varied_spec()
    schemas = spec["components"]["schemas"]
    schemas["custom_mode"] = schemas.pop("PlayFabValidation")
    schemas["Alias"]["$ref"] = "#/components/schemas/custom_mode"
    with pytest.raises(ValueError, match="Unsupported response header enum reference: #/components/schemas/custom_mode"):
        emit(spec)


def test_generated_numeric_wire_boundaries(monkeypatch):
    module = ModuleType("server_browser_models.numeric_headers")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(python_source(varied_spec()), module.__dict__)
    ratio = module.decode("two", 201, lambda _: ["12345678901234567e-17"]).ratio
    assert ratio.hex() == "0x1.f9add3746f65ep-4"
    assert module.decode("one", 400, lambda _: ["-0"]).count == 0
    for exact in [2**53 + 1, -(2**53 + 1), 2**63 - 1, -(2**63)]:
        number = module.decode("two", 201, lambda _: [str(exact)]).ratio
        assert type(number) is float and number == float(exact)
        assert module.encode(module.TwoHeaders(ratio=exact), 201)["x-ratio"] == str(number)
        integer = module.decode("one", 400, lambda _: [str(exact)]).count
        assert type(integer) is int and integer == exact
        assert module.encode(module.OneHeaders(count=integer), 400)["x-count"] == str(exact)
    for raw in [[], ["1e400"], ["true"], ["1", "2"]]:
        parsed = module.decode("two", 201, lambda _: raw)
        assert parsed.ratio is None
        assert type(parsed.scale) is float and parsed.scale == 2.0
    for raw_int in [str(2**63), str(-(2**63) - 1), "+0", "-00", "00", "-0.0", "0e0", "\v-0"]:
        assert module.decode("one", 400, lambda _: [raw_int]).count is None


def test_generated_string_wire_domain(monkeypatch):
    module = ModuleType("server_browser_models.string_headers")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(python_source(varied_spec()), module.__dict__)
    for text in ("", "~", "x y,z"):
        encoded = module.encode(module.TwoHeaders(etag=text), 201)
        assert module.decode("two", 201, httpx.Headers(encoded).get_list).etag == text
    for text in (" ", " x", "x ", "x\ty", "x\x7f", "café", "雪"):
        with pytest.raises(ValueError, match="etag"):
            module.encode(module.TwoHeaders(etag=text), 201)
        assert module.decode("two", 201, lambda _: [text]).etag is None


def test_admission_routes_share_no_store_enum():
    from server_browser_models.models import NoStore
    from server_browser_models.response_headers import (
        BeginGameJoinChallengeHeaders, IssueGameAdmissionHeaders, JwksHeaders, decode, encode,
    )
    for cls in (BeginGameJoinChallengeHeaders, IssueGameAdmissionHeaders, JwksHeaders):
        headers = cls(cache_control=NoStore.NO_MINUS_STORE)
        assert encode(headers, 200)["cache-control"] == "no-store"
        decoded = decode(cls.operation_id, 200, httpx.Headers({"Cache-Control": "no-store"}).get_list)
        assert decoded.cache_control is NoStore.NO_MINUS_STORE
        assert decode(cls.operation_id, 503, lambda _: ["no-store"]).cache_control is None
        for raw in (["no-store", "no-store"], ["no-store, no-store"]):
            assert decode(cls.operation_id, 200, lambda _: raw).cache_control is None


def test_server_encoder_uses_shared_alias_and_status_metadata(monkeypatch):
    module = ModuleType("server_browser_models.test_server_headers")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(python_source(varied_spec()), module.__dict__)
    assert module.encode(module.OneHeaders(policy=PlayFabValidation.DISABLED), 200, "one") == {"x-policy": "disabled"}
    assert module.encode(module.OneHeaders(count=42), 400) == {"x-count": "42"}
    assert module.encode(module.OneHeaders(retry=False), 503) == {"x-retry": "false"}
    assert module.encode(module.OneHeaders(), 204) == {}
    assert module.encode(module.TwoHeaders(ratio=1.5, etag='"abc,def"', cache_control="public, max-age=60"), 201) == {
        "x-ratio": "1.5", "etag": '"abc,def"', "cache-control": "public, max-age=60",
    }
    with pytest.raises(ValueError, match="operation"):
        module.encode(module.OneHeaders(), 200, "two")
    with pytest.raises(ValueError, match="status"):
        module.encode(module.OneHeaders(policy=PlayFabValidation.DISABLED), 204)
    with pytest.raises(ValueError, match="typed structure"):
        module.encode({"X-Policy": "disabled"}, 200)
    for headers, status in [
        (module.OneHeaders(policy="disabled"), 200),
        (module.OneHeaders(count=True), 400),
        (module.OneHeaders(count=2**64), 400),
        (module.OneHeaders(count="42"), 400),
        (module.OneHeaders(retry=0), 503),
        (module.TwoHeaders(ratio=float("nan")), 201),
        (module.TwoHeaders(ratio=10**400), 201),
        (module.TwoHeaders(etag="bad\r\nheader"), 201),
    ]:
        with pytest.raises(ValueError, match="header"):
            module.encode(headers, status)


def test_rust_varied_headers_compile_and_decode(tmp_path):
    _, contract = generation.load_contract(Path(__file__).resolve().parents[4])
    contract["components"]["schemas"]["PlayFabValidation"]["enum"].extend(
        ["mode{one}", r'mode"two\end']
    )
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/chiv2-server-browser-api.yaml").write_text(yaml.safe_dump(contract))
    rust.generate(tmp_path)
    fixture = Path(__file__).parent / "fixtures/headers"
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(fixture / name, tmp_path / name)
    (tmp_path / "src").mkdir()
    spec = varied_spec()
    spec["components"]["schemas"]["PlayFabValidation"] = contract["components"]["schemas"]["PlayFabValidation"]
    (tmp_path / "src/response_headers.rs").write_text(rust_source(spec))
    (tmp_path / "src/lib.rs").write_text('''
#[path = "../sdk/rust/server-browser-models/src/models/play_fab_validation.rs"]
mod models;
pub use models::PlayFabValidation;
mod response_headers;
pub use response_headers::*;
#[test]
fn status_and_types() {
    for wire in ["mode{one}", r#"mode"two\\end"#] {
        let policy = OneHeaders::from_headers(200, |_| vec![wire]).policy.unwrap();
        assert_eq!(policy.to_string(), wire);
        assert_eq!(serde_json::to_value(policy).unwrap(), wire);
    }
    let success = OneHeaders::from_headers(200, |_| vec!["disabled".into()]);
    assert_eq!(success.policy, Some(PlayFabValidation::Disabled));
    assert_eq!(success.count, None);
    let empty = OneHeaders::from_headers(204, |_| vec!["disabled".into()]);
    assert_eq!(empty.policy, None);
    assert_eq!(empty.retry, None);
    let error = OneHeaders::from_headers(400, |_| vec!["42".into()]);
    assert_eq!(error.count, Some(42));
    assert_eq!(error.retry, None);
    let fallback = OneHeaders::from_headers(503, |_| vec!["true".into()]);
    assert_eq!(fallback.retry, Some(true));
    let other = TwoHeaders::from_headers(201, |wire| vec![if wire == "x-ratio" { "1.5" } else { "abc" }.into()]);
    assert_eq!(other.ratio, Some(1.5));
    let ratio = TwoHeaders::from_headers(201, |_| vec!["12345678901234567e-17"]).ratio.unwrap();
    assert_eq!(ratio.to_bits(), 0x3fbf9add3746f65e);
    assert_eq!(OneHeaders::from_headers(400, |_| vec!["-0"]).count, Some(0));
    for exact in [9_007_199_254_740_993_i64, -9_007_199_254_740_993, i64::MAX, i64::MIN] {
        let raw = exact.to_string();
        assert_eq!(TwoHeaders::from_headers(201, |_| vec![&raw]).ratio, Some(exact as f64));
        assert_eq!(OneHeaders::from_headers(400, |_| vec![&raw]).count, Some(exact));
    }
    for raw in [vec![], vec!["1e400"], vec!["true"], vec!["1", "2"]] {
        let parsed = TwoHeaders::from_headers(201, |_| raw.clone());
        assert_eq!(parsed.ratio, None);
        assert_eq!(parsed.scale, Some(2.0));
    }
    for raw in ["9223372036854775808", "-9223372036854775809", "+0", "-00", "00", "-0.0", "0e0", "\\x0b-0"] {
        assert_eq!(OneHeaders::from_headers(400, |_| vec![raw]).count, None);
    }
    assert_eq!(other.etag.as_deref(), Some("abc"));
    assert_eq!(other.mode, Some(TwoHeadersMode::Value1));
    for raw in ["", "~", "x y,z"] {
        assert_eq!(TwoHeaders::from_headers(201, |_| vec![raw]).etag.as_deref(), Some(raw));
    }
    for raw in [" ", " x", "x ", "x\\ty", "x\\x7f", "café", "雪"] {
        assert_eq!(TwoHeaders::from_headers(201, |_| vec![raw]).etag, None);
    }
    let opaque = TwoHeaders::from_headers(201, |wire| vec![match wire {
        "etag" => "\\"abc,def\\"",
        "cache-control" => "public, max-age=60",
        _ => "1,2",
    }.into()]);
    assert_eq!(opaque.etag.as_deref(), Some("\\"abc,def\\""));
    assert_eq!(opaque.cache_control.as_deref(), Some("public, max-age=60"));
    assert_eq!(opaque.ratio, None);
    let duplicated = TwoHeaders::from_headers(201, |_| vec!["abc".into(), "def".into()]);
    assert_eq!(duplicated.etag, None);
    assert_eq!(OneHeaders::from_headers(400, |_| vec!["1,2".into()]).count, None);
    for (token, expected) in [("false", false), (" false", true), ("false\\t", true), ("true,false", true)] {
        assert_eq!(OneHeaders::from_headers(503, |_| vec![token]).retry, Some(expected));
    }
    for raw in [vec![], vec!["disabled", "disabled"], vec!["disabled", "enabled"], vec!["unknown"], vec!["disabled,enabled"], vec!["disabled "]] {
        let parsed = OneHeaders::from_headers(200, |_| raw.iter().map(|s| (*s).into()).collect());
        assert_eq!(parsed.policy, Some(PlayFabValidation::Enabled));
    }
}
''')
    subprocess.run(
        ["cargo", "test", "--locked", "--manifest-path", str(tmp_path / "Cargo.toml")],
        check=True, timeout=120,
    )


@pytest.mark.parametrize("raw", [
    [], [("X-PlayFab-Validation", "enabled")],
    [("X-PlayFab-Validation", "unknown")],
    [("X-PlayFab-Validation", "Disabled")],
    [("X-PlayFab-Validation", "disabled ")],
    [("X-PlayFab-Validation", "disabled,enabled")],
    [("X-PlayFab-Validation", "disabled"), ("X-PlayFab-Validation", "disabled")],
    [("X-PlayFab-Validation", "disabled"), ("X-PlayFab-Validation", "enabled")],
])
def test_client_policy_is_fail_closed_and_raw_headers_preserved(raw):
    response = httpx.Response(200, headers=raw, json={"servers": []})
    result = decode_response("get_servers", response)
    assert result.body.servers == []
    assert result.typed_headers.play_fab_validation == PlayFabValidation.ENABLED
    assert result.headers is response.headers and result.response is response
    assert result.status == 200


def test_error_and_success_header_structures_are_not_json_fields():
    for status in (200, 503):
        result = decode_response("jwks", httpx.Response(
            status, headers={"X-PlayFab-Validation": "disabled", "Cache-Control": "no-store"},
            json={"keys": []} if status == 200 else {"status": "error", "message": "failure"},
        ))
        assert result.typed_headers.play_fab_validation == PlayFabValidation.DISABLED
        assert result.typed_headers.cache_control == ("no-store" if status == 200 else None)
        assert "headers" not in result.body.model_dump()


def test_clients_expose_precise_route_header_types():
    from typing import get_args, get_type_hints
    from server_browser_client import Client, AsyncClient
    from server_browser_models.response_headers import GetServersHeaders, JwksHeaders
    for client in (Client, AsyncClient):
        assert get_args(get_type_hints(client.get_servers)["return"])[1] is GetServersHeaders
        assert get_args(get_type_hints(client.jwks)["return"])[1] is JwksHeaders


@pytest.mark.parametrize("schema", [
    {"type": "array", "items": {"type": "string"}},
    {"type": "object"},
    {"type": "string", "format": "date-time"},
    {"type": "string", "nullable": True},
    {"oneOf": [{"type": "string"}]},
    {"type": "boolean", "default": "false"},
    *({"type": "number", "default": value} for value in (
        float("nan"), float("inf"), float("-inf"), 10**400, int(sys.float_info.max) + 1, True,
        2**53 + 1, -(2**53 + 1),
    )),
    {"type": "string", "enum": []},
    {"type": "string", "enum": ["café"]},
    {"type": "string", "enum": ["tab\t"]},
    {"type": "string", "enum": [" padded"]},
    {"type": "string", "default": "padded "},
    {"type": "string", "default": "雪"},
    {"type": "string", "default": "\x7f"},
])
def test_unsupported_header_schemas_fail_explicitly(schema):
    spec = varied_spec()
    spec["components"]["headers"]["Policy"] = {"schema": schema}
    with pytest.raises(ValueError, match="[Hh]eader"):
        metadata(spec)


def test_required_response_header_fails_explicitly():
    spec = varied_spec()
    spec["components"]["headers"]["Policy"]["required"] = True
    with pytest.raises(ValueError, match="Required response headers"):
        metadata(spec)


@pytest.mark.parametrize("name", ["X-Ref", "X-Mut", "X-Gen", "X-Self", "X-_", "X-Return", "X-Operation-Id", "X-OperationId"])
@pytest.mark.parametrize("emit", [python_source, rust_source])
def test_invalid_field_names_rejected_by_both_generators(name, emit):
    spec = varied_spec()
    spec["paths"]["/one"]["get"]["responses"]["204"]["headers"] = {name: {"schema": {"type": "string"}}}
    with pytest.raises(ValueError, match=f"Unsupported response header field: {name}"):
        emit(spec)


@pytest.mark.parametrize(("first", "second", "collision"), [
    ("framework_response", "two", "FrameworkResponseHeaders"),
    ("one_two", "one__two", "OneTwoHeaders"),
    ("response", "two", "ResponseHeaders"),
])
def test_generated_route_type_names_must_be_unique(first, second, collision):
    spec = varied_spec()
    spec["paths"]["/one"]["get"]["operationId"] = first
    spec["paths"]["/two"]["post"]["operationId"] = second
    with pytest.raises(ValueError, match=f"Duplicate response header type: {collision}"):
        metadata(spec)


def test_inline_enum_cannot_shadow_another_exported_type():
    spec = varied_spec()
    spec["components"]["schemas"]["TwoHeadersMode"] = {"type": "object"}
    with pytest.raises(ValueError, match="Duplicate response header type: TwoHeadersMode"):
        metadata(spec)


def test_model_and_route_collide_after_model_name_conversion():
    spec = varied_spec()
    spec["paths"]["/one"]["get"]["operationId"] = "get_servers"
    spec["components"]["schemas"]["get_servers_headers"] = {"type": "object"}
    with pytest.raises(ValueError, match="Duplicate response header type: GetServersHeaders"):
        metadata(spec)


def test_unsupported_operation_identifier_fails_before_generation():
    spec = varied_spec()
    spec["paths"]["/one"]["get"]["operationId"] = "get-servers"
    with pytest.raises(ValueError, match="Unsupported response header operation ID: get-servers"):
        metadata(spec)


@pytest.mark.parametrize(("first", "second", "field"), [
    ("X-PlayFab", "x-playfab", "play_fab"),
    ("x-playfab", "X-PlayFab", "playfab"),
])
def test_case_variants_share_one_status_aware_field(first, second, field, monkeypatch):
    spec = varied_spec()
    responses = spec["paths"]["/one"]["get"]["responses"]
    header = {"schema": {"type": "number", "default": 0}}
    responses.update({"200": {"headers": {first: header}}, "default": {"headers": {second: header}}})
    module = ModuleType("server_browser_models.case_headers")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(python_source(spec), module.__dict__)
    for status in (200, 503):
        raw = httpx.Headers({second: "0.5"})
        parsed = module.decode("one", status, raw.get_list)
        assert getattr(parsed, field) == 0.5
        assert module.encode(parsed, status) == {"x-playfab": "0.5"}
        assert getattr(module.decode("one", status, lambda _: ["1", "2"]), field) == 0
    assert getattr(module.decode("one", 204, raw.get_list), field) is None
    with pytest.raises(ValueError, match="status"):
        module.encode(parsed, 204)
    assert rust_source(spec).count(f"pub {field}: Option<f64>") == 1
    responses["default"]["headers"][second] = {"schema": {"type": "number"}}
    with pytest.raises(ValueError, match="Incompatible response header declarations"):
        metadata(spec)


def test_distinct_wires_cannot_share_a_field():
    spec = varied_spec()
    responses = spec["paths"]["/one"]["get"]["responses"]
    responses["204"]["headers"] = {"Count": responses["400"]["headers"]["X-Count"]}
    with pytest.raises(ValueError, match="Incompatible response header declarations"):
        metadata(spec)


def test_duplicate_case_variant_in_same_status_is_rejected():
    spec = varied_spec()
    headers = spec["paths"]["/one"]["get"]["responses"]["400"]["headers"]
    headers["x-count"] = headers["X-Count"]
    with pytest.raises(ValueError, match="Duplicate response header field"):
        metadata(spec)
