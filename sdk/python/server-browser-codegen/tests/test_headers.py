"""Route metadata is independent of response bodies and enum ordering."""
from server_browser_client.runtime import decode_response
import shutil
import subprocess
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import ModuleType
from typing import get_args, get_type_hints

import httpx
import pytest

from server_browser_client import AsyncClient, Client
from server_browser_codegen.headers import metadata, python_source, rust_source
from server_browser_models.models import PlayFabValidation
from server_browser_models.response_headers import GetServersHeaders, JwksHeaders


def varied_spec():
    return {
        "paths": {
            "/one": {"get": {"operationId": "one", "responses": {
                "200": {"$ref": "#/components/responses/Alias"},
                "204": {"description": "empty"},
                "400": {"headers": {"X-Count": {"schema": {"type": "integer"}}}},
                "default": {"headers": {"X-Retry": {"schema": {"type": "boolean"}}}},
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


@pytest.fixture
def load_headers(monkeypatch):
    def load(spec):
        module = ModuleType("server_browser_models.test_headers")
        monkeypatch.setitem(sys.modules, module.__name__, module)
        exec(python_source(metadata(spec)), module.__dict__)
        return module

    return load


@pytest.fixture
def headers(load_headers):
    return load_headers(varied_spec())


@pytest.mark.parametrize(("status", "expected"), [
    (200, {"policy": PlayFabValidation.DISABLED}), (204, {}),
    (400, {"count": 42}), (503, {"retry": True}),
])
def test_status_selects_declared_fields(headers, status, expected):
    raw = httpx.Headers({"X-Policy": "disabled", "X-Count": "42", "X-Retry": "true"})
    assert headers.decode("one", status, raw.get_list) == headers.OneHeaders(**expected)


@pytest.mark.parametrize("values", [["disabled,enabled"], ["disabled", "disabled"], ["disabled", "enabled"]])
def test_ambiguous_enum_uses_default(headers, values):
    raw = httpx.Headers([("X-Policy", value) for value in values])
    assert headers.decode("one", 200, raw.get_list).policy is PlayFabValidation.ENABLED


def test_opaque_comma_strings_round_trip(headers):
    raw = httpx.Headers({"ETag": '"abc,def"', "Cache-Control": "public, max-age=60"})
    parsed = headers.decode("two", 201, raw.get_list)
    assert parsed.etag == raw['ETag']
    assert parsed.cache_control == raw['Cache-Control']
    encoded = headers.encode(parsed, 201)
    assert encoded["etag"] == parsed.etag
    assert encoded["cache-control"] == parsed.cache_control


def test_inline_enum_default_round_trips(headers):
    parsed = headers.decode("two", 201, lambda _: [])
    assert headers.encode(parsed, 201)["x-mode"] == "on, active"


def test_duplicate_etag_is_not_a_single_string(headers):
    raw = httpx.Headers([("ETag", "abc"), ("ETag", "def")])
    assert headers.decode("two", 201, raw.get_list).etag is None


@pytest.mark.parametrize(("status", "wire", "field"), [(400, "1,2", "count"), (503, "true,false", "retry")])
def test_comma_separated_scalars_are_invalid(headers, status, wire, field):
    assert getattr(headers.decode("one", status, lambda _: [wire]), field) is None


def test_header_ir_is_immutable():
    route = metadata(varied_spec())[0]
    with pytest.raises(FrozenInstanceError):
        route.name = "Changed"
    with pytest.raises(FrozenInstanceError):
        route.fields[0].wire = "changed"


def test_unverified_enum_reference_rejected():
    spec = varied_spec()
    schemas = spec["components"]["schemas"]
    schemas["custom_mode"] = schemas.pop("PlayFabValidation")
    schemas["Alias"]["$ref"] = "#/components/schemas/custom_mode"
    with pytest.raises(ValueError, match="Unsupported response header enum reference: #/components/schemas/custom_mode"):
        metadata(spec)


def test_fractional_number_rounds_to_binary64(headers):
    ratio = headers.decode("two", 201, lambda _: ["12345678901234567e-17"]).ratio
    assert ratio.hex() == "0x1.f9add3746f65ep-4"


INT_BOUNDARIES = [2**53 + 1, -(2**53 + 1), 2**63 - 1, -(2**63)]


@pytest.mark.parametrize("exact", INT_BOUNDARIES)
def test_number_headers_use_binary64(headers, exact):
    number = headers.decode("two", 201, lambda _: [str(exact)]).ratio
    assert type(number) is float and number == float(exact)
    assert headers.encode(headers.TwoHeaders(ratio=exact), 201)["x-ratio"] == str(number)


@pytest.mark.parametrize("wire", ["-0", *map(str, INT_BOUNDARIES)])
def test_integer_headers_preserve_precision(headers, wire):
    count = headers.decode("one", 400, lambda _: [wire]).count
    assert type(count) is int and count == int(wire)
    assert headers.encode(headers.OneHeaders(count=count), 400) == {"x-count": str(count)}


@pytest.mark.parametrize("raw", [[], ["1e400"], ["true"], ["1", "2"], ["1,2"]])
def test_invalid_number_uses_declared_default(headers, raw):
    parsed = headers.decode("two", 201, lambda _: raw)
    assert parsed.ratio is None
    assert type(parsed.scale) is float and parsed.scale == 2.0


@pytest.mark.parametrize("raw", [str(2**63), str(-(2**63) - 1), "+0", "-00", "00", "-0.0", "0e0", "\v-0"])
def test_invalid_int64_is_absent(headers, raw):
    assert headers.decode("one", 400, lambda _: [raw]).count is None


@pytest.mark.parametrize("text", ["", "~", "x y,z"])
def test_valid_strings_round_trip(headers, text):
    encoded = headers.encode(headers.TwoHeaders(etag=text), 201)
    assert headers.decode("two", 201, httpx.Headers(encoded).get_list).etag == text


INVALID_STRINGS = [" ", " x", "x ", "x\ty", "x\x7f", "café", "雪"]


@pytest.mark.parametrize("text", INVALID_STRINGS)
def test_invalid_strings_are_absent(headers, text):
    assert headers.decode("two", 201, lambda _: [text]).etag is None


@pytest.mark.parametrize("text", INVALID_STRINGS)
def test_encoder_rejects_invalid_strings(headers, text):
    with pytest.raises(ValueError, match="etag"):
        headers.encode(headers.TwoHeaders(etag=text), 201)


@pytest.mark.parametrize(("status", "fields", "expected"), [
    (200, {"policy": PlayFabValidation.DISABLED}, {"x-policy": "disabled"}),
    (400, {"count": 42}, {"x-count": "42"}), (503, {"retry": False}, {"x-retry": "false"}), (204, {}, {}),
])
def test_encode_declared_fields(headers, status, fields, expected):
    assert headers.encode(headers.OneHeaders(**fields), status, "one") == expected


def test_encoder_rejects_wrong_operation(headers):
    with pytest.raises(ValueError, match="operation"):
        headers.encode(headers.OneHeaders(), 200, "two")


def test_encoder_rejects_field_outside_declared_status(headers):
    with pytest.raises(ValueError, match="status"):
        headers.encode(headers.OneHeaders(policy=PlayFabValidation.DISABLED), 204)


def test_encoder_requires_typed_headers(headers):
    with pytest.raises(ValueError, match="typed structure"):
        headers.encode({"X-Policy": "disabled"}, 200)


@pytest.mark.parametrize(("route", "status", "fields"), [
    ("OneHeaders", 200, {"policy": "disabled"}), ("OneHeaders", 400, {"count": True}),
    ("OneHeaders", 400, {"count": 2**64}), ("OneHeaders", 400, {"count": "42"}),
    ("OneHeaders", 503, {"retry": 0}), ("TwoHeaders", 201, {"ratio": float("nan")}),
    ("TwoHeaders", 201, {"ratio": 10**400}), ("TwoHeaders", 201, {"etag": "bad\r\nheader"}),
])
def test_encoder_rejects_invalid_field_values(headers, route, status, fields):
    with pytest.raises(ValueError, match="header"):
        headers.encode(getattr(headers, route)(**fields), status)


def test_rust_varied_headers_compile_and_decode(tmp_path):
    fixture = Path(__file__).parent / "fixtures/headers"
    crate = tmp_path / "headers"
    shutil.copytree(fixture, crate)
    (crate / "src/response_headers.rs").write_text(rust_source(metadata(varied_spec())))
    subprocess.run(["cargo", "test", "--locked"], cwd=crate, check=True, timeout=120)


@pytest.mark.parametrize("client", [Client, AsyncClient])
@pytest.mark.parametrize(("method", "expected"), [("get_servers", GetServersHeaders), ("jwks", JwksHeaders)])
def test_clients_expose_precise_route_header_types(client, method, expected):
    assert get_args(get_type_hints(getattr(client, method))["return"])[1] is expected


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
def test_invalid_field_names_rejected(name):
    spec = varied_spec()
    spec["paths"]["/one"]["get"]["responses"]["204"]["headers"] = {name: {"schema": {"type": "string"}}}
    with pytest.raises(ValueError, match=f"Unsupported response header field: {name}"):
        metadata(spec)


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
@pytest.mark.parametrize("status", [200, 503])
def test_case_variants_share_one_status_aware_field(first, second, field, status, load_headers):
    spec = varied_spec()
    responses = spec["paths"]["/one"]["get"]["responses"]
    header = {"schema": {"type": "number", "default": 0}}
    responses.update({"200": {"headers": {first: header}}, "default": {"headers": {second: header}}})
    module = load_headers(spec)
    raw = httpx.Headers({second: "0.5"})
    parsed = module.decode("one", status, raw.get_list)
    assert getattr(parsed, field) == 0.5
    assert module.encode(parsed, status) == {"x-playfab": "0.5"}
    assert getattr(module.decode("one", status, lambda _: ["1", "2"]), field) == 0
    assert getattr(module.decode("one", 204, raw.get_list), field) is None


def test_conflicting_case_variant_defaults_are_rejected():
    spec = varied_spec()
    responses = spec["paths"]["/one"]["get"]["responses"]
    responses["default"]["headers"] = {"x-count": {"schema": {"type": "integer", "default": 0}}}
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
