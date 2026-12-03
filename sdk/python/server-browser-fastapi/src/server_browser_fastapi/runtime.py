"""Generated FastAPI transport support. DO NOT EDIT."""
from collections import deque
from functools import lru_cache
from ipaddress import IPv6Address, ip_address
import json
from itertools import chain
from math import ceil
import re
from threading import Lock
from time import monotonic
from typing import Any

from anyio import fail_after
from fastapi import Request, Response
from starlette.responses import JSONResponse
from starlette.requests import ClientDisconnect
from starlette.types import Message
from openapi_schema_validator import OAS30Validator
from server_browser_models.runtime import (
    DictKeyError, DictTypeError, SchemaValidationError, WireModel, contract, operation, parse_ip_address,
    to_wire, validate_model_schema,
)
from server_browser_server.runtime import ApiResponse
from server_browser_models.response_headers import FrameworkResponseHeaders, encode


class JsonMissing(Exception):
    pass


class PayloadTooLarge(Exception):
    pass


class JsonBodyTimeout(Exception):
    pass


class OperationThrottle:
    """Bounded, process-local rolling window for one operation."""

    def __init__(self, limit: int, *, capacity: int = 65_536):
        self._limit = limit
        self._capacity = capacity
        self._events: deque[tuple[float, str]] = deque()
        self._by_ip: dict[str, deque[float]] = {}
        self._lock = Lock()

    def retry_after(self, client_ip: str) -> int | None:
        try:
            address = ip_address(client_ip)
        except ValueError:
            key = ""  # Missing or invalid peer addresses share one budget.
        else:
            mapped = address.ipv4_mapped if isinstance(address, IPv6Address) else None
            key = str(mapped or address)
        with self._lock:
            now = monotonic()
            while self._events and self._events[0][0] <= now:
                _, expired_ip = self._events.popleft()
                expired_bucket = self._by_ip[expired_ip]
                expired_bucket.popleft()
                if not expired_bucket:
                    del self._by_ip[expired_ip]
            bucket = self._by_ip.get(key)
            retry_at = now
            if bucket is not None and len(bucket) >= self._limit:
                retry_at = bucket[0]
            if len(self._events) >= self._capacity:
                retry_at = max(retry_at, self._events[0][0])
            if retry_at > now:
                return ceil(retry_at - now)
            expires = now + 60
            if bucket is None:
                bucket = self._by_ip[key] = deque()
            bucket.append(expires)
            self._events.append((expires, key))
            return None


def validate_json_values(value: Any, max_depth: int) -> None:
    # Bound traversal state by depth, not the number of fields/items.
    pending = [iter((value,))]
    while pending:
        try:
            item = next(pending[-1])
        except StopIteration:
            pending.pop()
            continue
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                raise JsonMissing() from None
        elif isinstance(item, (dict, list)):
            if len(pending) > max_depth:
                raise JsonMissing()
            values = chain(item.keys(), item.values()) if isinstance(item, dict) else iter(item)
            pending.append(iter(values))


def automatic_options(path: str) -> Response | None:
    for template, operations in contract()["paths"].items():
        pattern = re.sub(r"\\\{[^{}]+\\\}", "[^/]+", re.escape(template))
        if re.fullmatch(pattern, path):
            methods = {method.upper() for method in operations if method in {"get", "post", "put", "patch", "delete", "head", "options"}}
            if "OPTIONS" in methods:
                return None
            if "GET" in methods:
                methods.add("HEAD")
            methods.add("OPTIONS")
            return Response(media_type="text/html", headers={"Allow": ", ".join(sorted(methods))})
    return None


async def read_body(request: Request) -> dict[str, Any]:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json" and not (media_type.startswith("application/") and media_type.endswith("+json")):
        raise JsonMissing()
    limit = contract()["x-max-json-body-bytes"]
    try:
        declared_size = int(request.headers.get("content-length", "0"))
    except ValueError:
        declared_size = 0
    if declared_size > limit:
        raise PayloadTooLarge()
    body = bytearray()
    try:
        with fail_after(contract()["x-json-body-timeout-seconds"]):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    raise PayloadTooLarge()
                body.extend(chunk)
    except TimeoutError:
        raise JsonBodyTimeout() from None
    except ClientDisconnect:
        raise JsonMissing() from None
    try:
        value = json.loads(body)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise JsonMissing() from None
    validate_json_values(value, contract()["x-max-json-depth"])
    if value is None:
        raise JsonMissing()
    if not isinstance(value, dict):
        raise DictTypeError("body", value, dict, type(value), {})
    return value


@lru_cache(maxsize=256)
def parameter_definition(operation_id: str, location: str, name: str) -> dict[str, Any]:
    try:
        parameters = operation(operation_id)[3]
    except ValueError:
        raise RuntimeError(f"Undeclared parameter {operation_id}.{name}") from None
    return next(p for p in parameters if p["name"] == name and p["in"] == location)


def read_parameter(operation_id: str, location: str, name: str, value: Any, application_validated: bool = False) -> Any:
    parameter = parameter_definition(operation_id, location, name)
    schema = parameter["schema"]
    if value is None or value == []:
        if "default" in schema:
            return schema["default"]
        if parameter.get("required") and not application_validated:
            raise DictKeyError(name, {})
        return None
    if isinstance(value, list) and schema.get("type") != "array":
        value = value[0]
    try:
        if schema.get("type") == "integer":
            value = int(value)
        elif schema.get("type") == "number":
            value = float(value)
        elif schema.get("type") == "boolean":
            value = {"true": True, "false": False}[value]
    except (ValueError, KeyError, TypeError):
        raise SchemaValidationError(f"Invalid parameter '{name}'") from None
    error = next(OAS30Validator({"components": contract()["components"], **schema}).iter_errors(value), None)
    if error is not None:
        raise SchemaValidationError(f"Invalid parameter '{name}': {error.message}")
    if schema.get("format") in {"ip-address", "legacy-ip-address"}:
        try:
            return parse_ip_address(value)
        except ValueError:
            raise SchemaValidationError(f"Invalid IP address parameter '{name}'") from None
    return value


def apply_framework_headers(message: Message, headers: FrameworkResponseHeaders) -> None:
    """Apply declared process-wide metadata, replacing duplicates case-insensitively."""
    if message["type"] == "http.response.start":
        encoded = {name.encode("ascii"): value.encode("latin-1")
                   for name, value in encode(headers, message["status"]).items()}
        message["headers"] = [(name, value) for name, value in message.get("headers", [])
                              if name.lower() not in encoded] + list(encoded.items())


def encode_json_response(body: Any, status: int, operation_id: str | None) -> Any:
    if operation_id is not None:
        responses = operation(operation_id)[2]["responses"]
        declaration = responses.get(str(status), responses.get("default", {}))
        schema = declaration.get("content", {}).get("application/json", {}).get("schema", {})
        if schema.get("$ref") == "#/components/schemas/BanListResponse":
            # Preserve legacy omission without hiding explicit null.
            value = (
                body.model_dump(mode="json", by_alias=True, exclude_unset=True)
                if isinstance(body, WireModel) else to_wire(body)
            )
            try:
                validate_model_schema("BanListResponse", value)
            except SchemaValidationError as error:
                # Response failures must not reach the request-validation handler.
                raise RuntimeError(f"Invalid BanListResponse for {operation_id}") from error
            return value
    return to_wire(body)


def render_response(result: ApiResponse[Any], operation_id: str | None = None) -> Response:
    headers = encode(result.headers, result.status, operation_id) if result.headers is not None else None
    if result.content_type != "application/json":
        return Response(result.body, status_code=result.status, media_type=result.content_type, headers=headers)
    body = encode_json_response(result.body, result.status, operation_id)
    return JSONResponse(body, status_code=result.status, headers=headers)
