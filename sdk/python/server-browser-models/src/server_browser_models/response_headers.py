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
    cache_control: Literal['no-store'] | None = None


@dataclass(frozen=True)
class LoginHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'login'


@dataclass(frozen=True)
class SendSwaggerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'send_swagger'


@dataclass(frozen=True)
class GetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_servers'


@dataclass(frozen=True)
class RegisterHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'register'


@dataclass(frozen=True)
class UpdateHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'update'


@dataclass(frozen=True)
class DeleteServerHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'delete_server'


@dataclass(frozen=True)
class HeartbeatHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'heartbeat'


@dataclass(frozen=True)
class CheckBannedHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'check_banned'


@dataclass(frozen=True)
class GetBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_ban_list'


@dataclass(frozen=True)
class AddToBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_ban_list'


@dataclass(frozen=True)
class RemoveFromBanListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_ban_list'


@dataclass(frozen=True)
class GetVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_verified_list'


@dataclass(frozen=True)
class AddToVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'add_to_verified_list'


@dataclass(frozen=True)
class RemoveFromVerifiedListHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'remove_from_verified_list'


@dataclass(frozen=True)
class TbioGetServersHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'tbio_get_servers'


@dataclass(frozen=True)
class GetMotdHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'get_motd'


@dataclass(frozen=True)
class PlayfabClientMatchmakeHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'playfab_client_matchmake'


@dataclass(frozen=True)
class FrameworkResponseHeaders(ResponseHeaders):
    operation_id: ClassVar[str] = 'framework_response'


__all__ = ['JwksHeaders', 'LoginHeaders', 'SendSwaggerHeaders', 'GetServersHeaders', 'RegisterHeaders', 'UpdateHeaders', 'DeleteServerHeaders', 'HeartbeatHeaders', 'CheckBannedHeaders', 'GetBanListHeaders', 'AddToBanListHeaders', 'RemoveFromBanListHeaders', 'GetVerifiedListHeaders', 'AddToVerifiedListHeaders', 'RemoveFromVerifiedListHeaders', 'TbioGetServersHeaders', 'GetMotdHeaders', 'PlayfabClientMatchmakeHeaders', 'FrameworkResponseHeaders']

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
        'cache_control': _HeaderField('cache-control', 'string', ('no-store',), None, None),

    }, {'default': (), '200': ('cache_control',)}),
    'login': _RouteHeaders(LoginHeaders, {

    }, {'default': (), '410': ()}),
    'send_swagger': _RouteHeaders(SendSwaggerHeaders, {

    }, {'default': (), '200': ()}),
    'get_servers': _RouteHeaders(GetServersHeaders, {

    }, {'default': (), '200': ()}),
    'register': _RouteHeaders(RegisterHeaders, {

    }, {'default': (), '400': (), '429': (), '201': ()}),
    'update': _RouteHeaders(UpdateHeaders, {

    }, {'401': (), 'default': (), '400': (), '403': (), '404': (), '200': ()}),
    'delete_server': _RouteHeaders(DeleteServerHeaders, {

    }, {'default': (), '400': (), '404': (), '403': (), '200': ()}),
    'heartbeat': _RouteHeaders(HeartbeatHeaders, {

    }, {'401': (), 'default': (), '400': (), '403': (), '404': (), '200': ()}),
    'check_banned': _RouteHeaders(CheckBannedHeaders, {

    }, {'default': (), '200': ()}),
    'get_ban_list': _RouteHeaders(GetBanListHeaders, {

    }, {'default': (), '403': (), '200': ()}),
    'add_to_ban_list': _RouteHeaders(AddToBanListHeaders, {

    }, {'default': (), '400': (), '403': (), '200': ()}),
    'remove_from_ban_list': _RouteHeaders(RemoveFromBanListHeaders, {

    }, {'400': (), 'default': (), '403': (), '200': ()}),
    'get_verified_list': _RouteHeaders(GetVerifiedListHeaders, {

    }, {'default': (), '403': (), '200': ()}),
    'add_to_verified_list': _RouteHeaders(AddToVerifiedListHeaders, {

    }, {'default': (), '400': (), '403': (), '200': ()}),
    'remove_from_verified_list': _RouteHeaders(RemoveFromVerifiedListHeaders, {

    }, {'400': (), 'default': (), '403': (), '200': ()}),
    'tbio_get_servers': _RouteHeaders(TbioGetServersHeaders, {

    }, {'default': (), '200': ()}),
    'get_motd': _RouteHeaders(GetMotdHeaders, {

    }, {'default': (), '200': ()}),
    'playfab_client_matchmake': _RouteHeaders(PlayfabClientMatchmakeHeaders, {

    }, {'default': (), '400': (), '404': (), '200': ()}),
    'framework_response': _RouteHeaders(FrameworkResponseHeaders, {

    }, {'default': ()}),
}
