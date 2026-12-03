"""Generated HTTP metadata; not JSON body models."""
from dataclasses import dataclass
import json
import math
from typing import Any, Callable, Literal
from . import models

@dataclass(frozen=True)
class JwksHeaders:
    play_fab_validation: models.PlayFabValidation | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class IssueGameAdmissionHeaders:
    play_fab_validation: models.PlayFabValidation | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class BeginGameJoinChallengeHeaders:
    play_fab_validation: models.PlayFabValidation | None = None
    cache_control: Literal['no-store'] | None = None

@dataclass(frozen=True)
class SendSwaggerHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class GetServersHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class RegisterHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class UpdateHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class DeleteServerHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class HeartbeatHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class CheckBannedHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class GetBanListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class AddToBanListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class RemoveFromBanListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class GetVerifiedListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class AddToVerifiedListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class RemoveFromVerifiedListHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class TbioGetServersHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class GetMotdHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

@dataclass(frozen=True)
class PlayfabClientMatchmakeHeaders:
    play_fab_validation: models.PlayFabValidation | None = None

__all__ = ['JwksHeaders', 'IssueGameAdmissionHeaders', 'BeginGameJoinChallengeHeaders', 'SendSwaggerHeaders', 'GetServersHeaders', 'RegisterHeaders', 'UpdateHeaders', 'DeleteServerHeaders', 'HeartbeatHeaders', 'CheckBannedHeaders', 'GetBanListHeaders', 'AddToBanListHeaders', 'RemoveFromBanListHeaders', 'GetVerifiedListHeaders', 'AddToVerifiedListHeaders', 'RemoveFromVerifiedListHeaders', 'TbioGetServersHeaders', 'GetMotdHeaders', 'PlayfabClientMatchmakeHeaders']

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
    'jwks': (JwksHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation', 'cache_control']}),
    'issue_game_admission': (IssueGameAdmissionHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation', 'cache_control']}),
    'begin_game_join_challenge': (BeginGameJoinChallengeHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation), 'cache_control': ('cache-control', {'type': 'string', 'enum': ['no-store']}, None)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation', 'cache_control']}),
    'send_swagger': (SendSwaggerHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'get_servers': (GetServersHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'register': (RegisterHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '400': ['play_fab_validation'], '429': ['play_fab_validation'], '201': ['play_fab_validation']}),
    'update': (UpdateHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'401': ['play_fab_validation'], 'default': ['play_fab_validation'], '400': ['play_fab_validation'], '403': ['play_fab_validation'], '404': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'delete_server': (DeleteServerHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '400': ['play_fab_validation'], '404': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'heartbeat': (HeartbeatHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'401': ['play_fab_validation'], 'default': ['play_fab_validation'], '400': ['play_fab_validation'], '403': ['play_fab_validation'], '404': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'check_banned': (CheckBannedHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'get_ban_list': (GetBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'add_to_ban_list': (AddToBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '400': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'remove_from_ban_list': (RemoveFromBanListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'400': ['play_fab_validation'], 'default': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'get_verified_list': (GetVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'add_to_verified_list': (AddToVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '400': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'remove_from_verified_list': (RemoveFromVerifiedListHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'400': ['play_fab_validation'], 'default': ['play_fab_validation'], '403': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'tbio_get_servers': (TbioGetServersHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'get_motd': (GetMotdHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '200': ['play_fab_validation']}),
    'playfab_client_matchmake': (PlayfabClientMatchmakeHeaders, {'play_fab_validation': ('x-playfab-validation', {'type': 'string', 'enum': ['enabled', 'disabled'], 'default': 'enabled'}, models.PlayFabValidation)}, {'default': ['play_fab_validation'], '400': ['play_fab_validation'], '404': ['play_fab_validation'], '200': ['play_fab_validation']}),
}
