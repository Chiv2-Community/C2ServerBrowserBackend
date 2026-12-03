"""Generated HTTP metadata; not JSON body models."""
from dataclasses import dataclass
from enum import Enum
import json
import math
from typing import Any, Callable, ClassVar, Literal
from . import models

class ResponseHeaders:
    """Typed metadata accepted by the generated server encoder."""
    operation_id: ClassVar[str]

@dataclass(frozen=True)
class JwksHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'jwks'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class IssueGameAdmissionHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'issue_game_admission'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class BeginGameJoinChallengeHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'begin_game_join_challenge'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class SendSwaggerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'send_swagger'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class GetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_servers'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class RegisterHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'register'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class UpdateHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'update'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class DeleteServerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'delete_server'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class HeartbeatHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'heartbeat'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class CheckBannedHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'check_banned'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class GetBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_ban_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class AddToBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_ban_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class RemoveFromBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_ban_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class GetVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_verified_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class AddToVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_verified_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class RemoveFromVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_verified_list'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class TbioGetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'tbio_get_servers'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class GetMotdHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_motd'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class PlayfabClientMatchmakeHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'playfab_client_matchmake'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

@dataclass(frozen=True)
class FrameworkResponseHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'framework_response'
    play_fab_validation: models.PlayFabValidation | None = None
    access_control_expose_headers: models.PolicyExposure | None = None

__all__ = ['JwksHeaders', 'IssueGameAdmissionHeaders', 'BeginGameJoinChallengeHeaders', 'SendSwaggerHeaders', 'GetServersHeaders', 'RegisterHeaders', 'UpdateHeaders', 'DeleteServerHeaders', 'HeartbeatHeaders', 'CheckBannedHeaders', 'GetBanListHeaders', 'AddToBanListHeaders', 'RemoveFromBanListHeaders', 'GetVerifiedListHeaders', 'AddToVerifiedListHeaders', 'RemoveFromVerifiedListHeaders', 'TbioGetServersHeaders', 'GetMotdHeaders', 'PlayfabClientMatchmakeHeaders', 'FrameworkResponseHeaders']

def encode(headers: ResponseHeaders, status: int, operation_id: str | None = None) -> dict[str, str]:
    """Validate typed server metadata and encode only status-declared fields."""
    if not isinstance(headers, ResponseHeaders):
        raise ValueError("Response headers require a generated typed structure")
    cls, fields, responses = _ROUTES[headers.operation_id]
    if type(headers) is not cls or (operation_id is not None and headers.operation_id != operation_id):
        raise ValueError("Response headers do not match the operation")
    applicable = responses.get(str(status), responses.get("default", []))
    result = {}
    for field, (wire, schema, enum_type) in fields.items():
        value = getattr(headers, field)
        if value is None:
            continue
        if field not in applicable:
            raise ValueError(f"Response header {wire} is not declared for status {status}")
        if enum_type is not None and not isinstance(value, enum_type):
            raise ValueError(f"Response header {wire} requires {enum_type.__name__}")
        if isinstance(value, Enum):
            value = value.value
        if schema["type"] == "string":
            valid = isinstance(value, str)
        elif schema["type"] == "integer":
            valid = type(value) is int and -(2**63) <= value < 2**63
        elif schema["type"] == "boolean":
            valid = type(value) is bool
        else:
            try:
                valid = type(value) in (int, float) and math.isfinite(value)
            except OverflowError:
                valid = False
        if not valid or ("enum" in schema and value not in schema["enum"]):
            raise ValueError(f"Invalid response header {wire}")
        text = value if isinstance(value, str) else json.dumps(value)
        if any(ord(char) < 32 or ord(char) == 127 for char in text):
            raise ValueError(f"Invalid response header {wire}")
        text.encode("latin-1")
        result[wire] = text
    return result


def decode(operation_id: str, status: int, values: Callable[[str], list[str]]) -> Any:
    cls, fields, responses = _ROUTES[operation_id]
    applicable = responses.get(str(status), responses.get("default", []))
    result = {}
    for field in applicable:
        wire, schema, enum_type = fields[field]
        raw = values(wire)
        value = schema.get("default")
        if len(raw) == 1:
            text = raw[0]
            parsed: Any
            try:
                if schema["type"] == "string":
                    parsed = text
                elif schema["type"] == "boolean":
                    parsed = {"true": True, "false": False}[text]
                elif schema["type"] == "integer":
                    parsed = json.loads(text)
                    if type(parsed) is not int or not -(2**63) <= parsed < 2**63:
                        raise ValueError("Invalid int64 header")
                else:
                    parsed = json.loads(text)
                    if type(parsed) not in (int, float) or not math.isfinite(parsed):
                        raise ValueError("Invalid number header")
                if "enum" not in schema or parsed in schema["enum"]:
                    value = parsed
            except (ValueError, KeyError, OverflowError):
                pass
        if value is not None and enum_type is not None:
            value = enum_type(value)
        result[field] = value
    return cls(**result)


_ROUTES: dict[str, Any] = {
    'jwks': (JwksHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers', 'cache_control']}),
    'issue_game_admission': (IssueGameAdmissionHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers', 'cache_control']}),
    'begin_game_join_challenge': (BeginGameJoinChallengeHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers', 'cache_control']}),
    'send_swagger': (SendSwaggerHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'get_servers': (GetServersHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'register': (RegisterHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '429': ['play_fab_validation', 'access_control_expose_headers'], '201': ['play_fab_validation', 'access_control_expose_headers']}),
    'update': (UpdateHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'401': ['play_fab_validation', 'access_control_expose_headers'], 'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '404': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'delete_server': (DeleteServerHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '404': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'heartbeat': (HeartbeatHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'401': ['play_fab_validation', 'access_control_expose_headers'], 'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '404': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'check_banned': (CheckBannedHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'get_ban_list': (GetBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'add_to_ban_list': (AddToBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'remove_from_ban_list': (RemoveFromBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'400': ['play_fab_validation', 'access_control_expose_headers'], 'default': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'get_verified_list': (GetVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'add_to_verified_list': (AddToVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'remove_from_verified_list': (RemoveFromVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'400': ['play_fab_validation', 'access_control_expose_headers'], 'default': ['play_fab_validation', 'access_control_expose_headers'], '403': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'tbio_get_servers': (TbioGetServersHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'get_motd': (GetMotdHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'playfab_client_matchmake': (PlayfabClientMatchmakeHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers'], '400': ['play_fab_validation', 'access_control_expose_headers'], '404': ['play_fab_validation', 'access_control_expose_headers'], '200': ['play_fab_validation', 'access_control_expose_headers']}),
    'framework_response': (FrameworkResponseHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'access_control_expose_headers': ('access-control-expose-headers', {'type': 'string', 'enum': ['X-PlayFab-Validation']}, models.PolicyExposure)}, {'default': ['play_fab_validation', 'access_control_expose_headers']}),
}
