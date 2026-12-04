"""Generated HTTP metadata; not JSON body models."""
import builtins as _builtins
from dataclasses import dataclass
from enum import Enum
import json
import math
import re
from typing import Callable, ClassVar, Literal, cast
from . import models as _models

_HEADER_TEXT = re.compile('(?:[!-~](?:[ -~]*[!-~])?)?')


class ResponseHeaders:
    """Typed metadata accepted by the generated server encoder."""
    operation_id: ClassVar[str]


@dataclass(frozen=True)
class _HeaderField:
    wire: str
    kind: str
    enum: tuple[str, ...] | None
    enum_type: type[Enum] | None
    default: str | int | float | bool | None


@dataclass(frozen=True)
class _RouteHeaders:
    cls: type[ResponseHeaders]
    fields: dict[str, _HeaderField]
    responses: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class JwksHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'jwks'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    cache_control: _models.NoStore | None = None


@dataclass(frozen=True)
class IssueGameAdmissionHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'issue_game_admission'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    retry_after: _builtins.int | None = None
    cache_control: _models.NoStore | None = None


@dataclass(frozen=True)
class BeginGameJoinChallengeHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'begin_game_join_challenge'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    retry_after: _builtins.int | None = None
    cache_control: _models.NoStore | None = None


@dataclass(frozen=True)
class SendSwaggerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'send_swagger'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class GetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_servers'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class RegisterHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'register'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    retry_after: _builtins.int | None = None


@dataclass(frozen=True)
class RegisterUnlistedHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'register_unlisted'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    retry_after: _builtins.int | None = None


@dataclass(frozen=True)
class UpdateHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'update'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class DeleteServerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'delete_server'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class HeartbeatHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'heartbeat'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None
    retry_after: _builtins.int | None = None


@dataclass(frozen=True)
class CheckBannedHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'check_banned'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class GetBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_ban_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class AddToBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_ban_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class RemoveFromBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_ban_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class GetVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_verified_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class AddToVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_verified_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class RemoveFromVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_verified_list'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class TbioGetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'tbio_get_servers'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class GetMotdHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_motd'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class PlayfabClientMatchmakeHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'playfab_client_matchmake'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


@dataclass(frozen=True)
class FrameworkResponseHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'framework_response'
    play_fab_validation: _models.PlayFabValidation | None = None
    access_control_expose_headers: _models.PolicyExposure | None = None


__all__ = ['JwksHeaders', 'IssueGameAdmissionHeaders', 'BeginGameJoinChallengeHeaders', 'SendSwaggerHeaders', 'GetServersHeaders', 'RegisterHeaders', 'RegisterUnlistedHeaders', 'UpdateHeaders', 'DeleteServerHeaders', 'HeartbeatHeaders', 'CheckBannedHeaders', 'GetBanListHeaders', 'AddToBanListHeaders', 'RemoveFromBanListHeaders', 'GetVerifiedListHeaders', 'AddToVerifiedListHeaders', 'RemoveFromVerifiedListHeaders', 'TbioGetServersHeaders', 'GetMotdHeaders', 'PlayfabClientMatchmakeHeaders', 'FrameworkResponseHeaders']

def encode(headers: ResponseHeaders, status: int, operation_id: str | None = None) -> dict[str, str]:
    """Validate typed server metadata and encode only status-declared fields."""
    if not isinstance(headers, ResponseHeaders):
        raise ValueError("Response headers require a generated typed structure")
    route = _ROUTES[headers.operation_id]
    if type(headers) is not route.cls or (operation_id is not None and headers.operation_id != operation_id):
        raise ValueError("Response headers do not match the operation")
    applicable = route.responses.get(str(status), route.responses.get("default", ()))
    result = {}
    for field, descriptor in route.fields.items():
        wire, enum_type = descriptor.wire, descriptor.enum_type
        value = getattr(headers, field)
        if value is None:
            continue
        if field not in applicable:
            raise ValueError(f"Response header {wire} is not declared for status {status}")
        if enum_type is not None and not isinstance(value, enum_type):
            raise ValueError(f"Response header {wire} requires {enum_type.__name__}")
        if isinstance(value, Enum):
            value = value.value
        if descriptor.kind == "string":
            valid = isinstance(value, str) and _HEADER_TEXT.fullmatch(value) is not None
        elif descriptor.kind == "integer":
            valid = type(value) is int and -(2**63) <= value < 2**63
        elif descriptor.kind == "boolean":
            valid = type(value) is bool
        else:
            try:
                valid = type(value) in (int, float)
                if valid:
                    value = float(value)
                    valid = math.isfinite(value)
            except OverflowError:
                valid = False
        if not valid or (descriptor.enum is not None and value not in descriptor.enum):
            raise ValueError(f"Invalid response header {wire}")
        result[wire] = value if isinstance(value, str) else json.dumps(value)
    return result


def decode(operation_id: str, status: int, values: Callable[[str], list[str]]) -> ResponseHeaders:
    route = _ROUTES[operation_id]
    applicable = route.responses.get(str(status), route.responses.get("default", ()))
    result: dict[str, object] = {}
    for field in applicable:
        descriptor = route.fields[field]
        raw = values(descriptor.wire)
        value: object = descriptor.default
        if len(raw) == 1:
            text = raw[0]
            parsed: object
            try:
                if descriptor.kind == "string":
                    if not _HEADER_TEXT.fullmatch(text):
                        raise ValueError("Invalid string header")
                    parsed = text
                elif descriptor.kind == "boolean":
                    parsed = {"true": True, "false": False}[text]
                elif descriptor.kind == "integer":
                    parsed = json.loads(text)
                    if type(parsed) is not int or not -(2**63) <= parsed < 2**63:
                        raise ValueError("Invalid int64 header")
                else:
                    parsed = json.loads(text, parse_int=float)
                    if type(parsed) is not float or not math.isfinite(parsed):
                        raise ValueError("Invalid number header")
                if descriptor.enum is None or parsed in descriptor.enum:
                    value = parsed
            except (ValueError, KeyError, OverflowError):
                pass
        if value is not None and descriptor.enum_type is not None:
            value = descriptor.enum_type(value)
        result[field] = value
    return cast(Callable[..., ResponseHeaders], route.cls)(**result)


_ROUTES: dict[str, _RouteHeaders] = {
    'jwks': _RouteHeaders(JwksHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'cache_control': _HeaderField('cache-control', 'string', ('no-store',), _models.NoStore, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers', 'cache_control')}),
    'issue_game_admission': _RouteHeaders(IssueGameAdmissionHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'retry_after': _HeaderField('retry-after', 'integer', None, None, None),
        'cache_control': _HeaderField('cache-control', 'string', ('no-store',), _models.NoStore, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '429': ('play_fab_validation', 'access_control_expose_headers', 'retry_after'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers', 'cache_control')}),
    'begin_game_join_challenge': _RouteHeaders(BeginGameJoinChallengeHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'retry_after': _HeaderField('retry-after', 'integer', None, None, None),
        'cache_control': _HeaderField('cache-control', 'string', ('no-store',), _models.NoStore, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '429': ('play_fab_validation', 'access_control_expose_headers', 'retry_after'), '200': ('play_fab_validation', 'access_control_expose_headers', 'cache_control')}),
    'send_swagger': _RouteHeaders(SendSwaggerHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'get_servers': _RouteHeaders(GetServersHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'register': _RouteHeaders(RegisterHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'retry_after': _HeaderField('retry-after', 'integer', None, None, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '429': ('play_fab_validation', 'access_control_expose_headers', 'retry_after'), '201': ('play_fab_validation', 'access_control_expose_headers')}),
    'register_unlisted': _RouteHeaders(RegisterUnlistedHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'retry_after': _HeaderField('retry-after', 'integer', None, None, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '429': ('play_fab_validation', 'access_control_expose_headers', 'retry_after'), '201': ('play_fab_validation', 'access_control_expose_headers')}),
    'update': _RouteHeaders(UpdateHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'401': ('play_fab_validation', 'access_control_expose_headers'), 'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '404': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'delete_server': _RouteHeaders(DeleteServerHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '404': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'heartbeat': _RouteHeaders(HeartbeatHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),
        'retry_after': _HeaderField('retry-after', 'integer', None, None, None),

    }, {'429': ('play_fab_validation', 'access_control_expose_headers', 'retry_after'), '401': ('play_fab_validation', 'access_control_expose_headers'), 'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '404': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'check_banned': _RouteHeaders(CheckBannedHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'get_ban_list': _RouteHeaders(GetBanListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'add_to_ban_list': _RouteHeaders(AddToBanListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'remove_from_ban_list': _RouteHeaders(RemoveFromBanListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'400': ('play_fab_validation', 'access_control_expose_headers'), 'default': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'get_verified_list': _RouteHeaders(GetVerifiedListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'add_to_verified_list': _RouteHeaders(AddToVerifiedListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'remove_from_verified_list': _RouteHeaders(RemoveFromVerifiedListHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'400': ('play_fab_validation', 'access_control_expose_headers'), 'default': ('play_fab_validation', 'access_control_expose_headers'), '403': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'tbio_get_servers': _RouteHeaders(TbioGetServersHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'get_motd': _RouteHeaders(GetMotdHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'playfab_client_matchmake': _RouteHeaders(PlayfabClientMatchmakeHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers'), '400': ('play_fab_validation', 'access_control_expose_headers'), '404': ('play_fab_validation', 'access_control_expose_headers'), '200': ('play_fab_validation', 'access_control_expose_headers')}),
    'framework_response': _RouteHeaders(FrameworkResponseHeaders, {
        'play_fab_validation': _HeaderField('x-playfab-validation', 'string', ('enabled', 'disabled'), _models.PlayFabValidation, 'enabled'),
        'access_control_expose_headers': _HeaderField('access-control-expose-headers', 'string', ('X-PlayFab-Validation',), _models.PolicyExposure, None),

    }, {'default': ('play_fab_validation', 'access_control_expose_headers')}),
}
