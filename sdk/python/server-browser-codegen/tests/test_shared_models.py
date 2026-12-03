"""Shared header models work without a client transport."""

import pytest
from openapi_schema_validator import OAS30Validator
from pydantic import Field, TypeAdapter, ValidationError

from server_browser_models.models import PlayFabValidation
from server_browser_models import runtime


def test_header_enum_roundtrips_without_client():
    adapter = TypeAdapter(PlayFabValidation)
    assert issubclass(PlayFabValidation, str)
    for value in ("enabled", "disabled"):
        policy = PlayFabValidation(value)
        assert adapter.validate_json(f'"{value}"') is policy
        assert adapter.dump_json(policy) == f'"{value}"'.encode()
    with pytest.raises(ValidationError):
        adapter.validate_json('"unknown"')


def test_referenced_enum_field_decodes_and_serializes(monkeypatch):
    class PolicyEnvelope(runtime.WireModel):
        policy: PlayFabValidation = Field(json_schema_extra={"nullable": False})

    schema = {
        "type": "object",
        "properties": {"policy": {"$ref": "#/components/schemas/PlayFabValidation"}},
        "components": runtime.contract()["components"],
    }
    monkeypatch.setattr(runtime, "validator", lambda name: OAS30Validator(schema))
    for wire in ("enabled", "disabled"):
        envelope = PolicyEnvelope.from_json({"policy": wire})
        assert envelope.policy is PlayFabValidation(wire)
        assert runtime.to_wire(envelope) == {"policy": wire}
    for invalid in ("unknown", 1, [], {}):
        with pytest.raises(runtime.DictTypeError):
            PolicyEnvelope.from_json({"policy": invalid})
