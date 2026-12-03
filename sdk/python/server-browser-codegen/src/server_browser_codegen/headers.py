"""Small shared, status-aware response-header code generation."""

from __future__ import annotations

import json
import keyword
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from importlib.resources import files
from string import Template


@dataclass(frozen=True)
class HeaderField:
    name: str
    wire: str
    kind: str
    enum: tuple[str, ...] | None
    enum_type: str | None
    default: str | int | float | bool | None
    has_default: bool


@dataclass(frozen=True)
class RouteHeaders:
    operation_id: str
    name: str
    fields: tuple[HeaderField, ...]
    responses: tuple[tuple[str, tuple[str, ...]], ...]


def operations(spec: dict) -> Iterator[tuple[dict, dict]]:
    for path in spec.get("paths", {}).values():
        for method, operation in path.items():
            if method in {"get", "post", "put", "delete", "patch", "head", "options"}:
                yield path, operation


def normalize_response_headers(spec: dict, routes: Sequence[RouteHeaders]) -> None:
    """Annotate generator input, never the source contract."""
    names = {route.operation_id: route.name for route in routes}
    for _, operation in operations(spec):
        operation["x-response-headers"] = names[operation["operationId"]]


def render(template: str, **context: str) -> str:
    return Template(files("server_browser_codegen").joinpath("templates", template).read_text()).substitute(context)


def resolve(spec: dict, value: dict) -> tuple[dict, str | None]:
    """Return the declaration and the final reference, if it had one."""
    seen = set()
    ref = None
    while "$ref" in value:
        if set(value) != {"$ref"}:
            raise ValueError("Response header reference siblings are unsupported")
        ref = value["$ref"]
        if ref in seen:
            raise ValueError("Cyclic response header reference")
        seen.add(ref)
        value = spec
        for part in ref.removeprefix("#/").split("/"):
            value = value[part.replace("~1", "/").replace("~0", "~")]
    return value, ref


def camel(name: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in name.split("_"))


# Strict and reserved Rust keywords, plus the standalone wildcard.
RUST_RESERVED = frozenset("""
    _ abstract as async await become box break const continue crate do dyn else enum
    extern false final fn for gen if impl in let loop macro match mod move mut override
    priv pub ref return self static struct super trait true try type typeof unsafe
    unsized use virtual where while yield
""".split())


def field_name(wire: str) -> str:
    stem = wire[2:] if wire.lower().startswith("x-") else wire
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", stem)
    name = name.replace("-", "_").lower()
    if (not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name)
            or name in RUST_RESERVED or name == "operation_id"):
        raise ValueError(f"Unsupported response header field: {wire}")
    return name


def header_field(spec: dict, wire: str, header: dict) -> HeaderField:
    """Validate and resolve one declaration without retaining mutable schemas."""
    header, _ = resolve(spec, header)
    if header.get("required"):
        raise ValueError(f"Required response headers are unsupported: {wire}")
    if set(header) - {"description", "schema", "required", "deprecated", "style", "explode", "example", "examples"}:
        raise ValueError(f"Unsupported response header declaration: {wire}")
    if header.get("style", "simple") != "simple" or header.get("explode", False):
        raise ValueError("Unsupported response header serialization")
    schema, reference = resolve(spec, header.get("schema", {}))
    if set(schema) - {"type", "enum", "default", "description", "title", "example"}:
        raise ValueError(f"Unsupported response header schema: {wire}")
    if schema.get("type") not in {"string", "integer", "number", "boolean"}:
        raise ValueError(f"Unsupported response header type: {wire}")
    typ = schema["type"]
    if "enum" in schema and (typ != "string" or not all(isinstance(v, str) for v in schema["enum"])):
        raise ValueError("Only string response header enums are supported")
    if "enum" in schema and not schema["enum"]:
        raise ValueError("Response header enums must not be empty")
    # Rust's HTTP HeaderValue::to_str only exposes visible ASCII; the Python
    # encoder also excludes control characters. Keep declared text portable.
    for literal in (*schema.get("enum", ()), schema.get("default")):
        if isinstance(literal, str) and not re.fullmatch(r"[ -~]*", literal):
            raise ValueError(f"Unsupported response header text literal: {wire}")
    if "default" in schema:
        default = schema["default"]
        valid = {
            "string": isinstance(default, str),
            "integer": type(default) is int and -(2**63) <= default < 2**63,
            "number": type(default) in (int, float) and -sys.float_info.max <= default <= sys.float_info.max,
            "boolean": type(default) is bool,
        }[typ]
        if not valid:
            raise ValueError("Response header default has the wrong type")
        if typ == "number" and type(default) is int and abs(default) > 2**53:
            raise ValueError("Response header number default exceeds the exact integer range")
        if schema.get("enum") and default not in schema["enum"]:
            raise ValueError("Response header default must be an enum member")
    enum_type = reference.rsplit("/", 1)[1] if reference and "enum" in schema else None
    # Restrict shared symbols to compound PascalCase words: no recasing,
    # acronym splitting, primitive names, or keyword escaping.
    if enum_type is not None and (
        reference != f"#/components/schemas/{enum_type}"
        or not re.fullmatch(r"(?:[A-Z][a-z]+){2,}", enum_type)
    ):
        raise ValueError(f"Unsupported response header enum reference: {reference}")
    default = schema.get("default")
    if typ == "number" and default is not None:
        default = float(default)
    return HeaderField(
        field_name(wire), wire.lower(), typ,
        tuple(schema["enum"]) if "enum" in schema else None,
        enum_type, default, "default" in schema,
    )


def metadata(spec: dict) -> tuple[RouteHeaders, ...]:
    result = []
    type_names = {"responseheaders"}
    for model in spec.get("components", {}).get("schemas", {}):
        # Both model generators recase names. Bound the alphabet so removing
        # underscores and case covers their word-boundary transformations.
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", model):
            raise ValueError(f"Unsupported response header model name: {model}")
        key = model.replace("_", "").lower()
        if key == "responseheaders":
            raise ValueError(f"Duplicate response header type: {model}")
        type_names.add(key)
    route_operations = [operation for _, operation in operations(spec)]
    route_operations.append({"operationId": "framework_response", "responses": {
        "default": {"headers": spec.get("x-framework-response-headers", {})},
    }})
    for operation in route_operations:
        fields: dict[str, HeaderField] = {}
        spellings: dict[str, str] = {}
        responses = {}
        for status, response in operation["responses"].items():
            status = str(status)
            if status != "default" and not re.fullmatch(r"[1-5][0-9]{2}", status):
                raise ValueError("Unsupported response header status selector")
            members = []
            response, _ = resolve(spec, response)
            for wire, header in response.get("headers", {}).items():
                if not wire.isascii():
                    raise ValueError(f"Unsupported response header field: {wire}")
                # HTTP names are case-insensitive; retain the first spelling's word boundaries.
                definition = header_field(spec, spellings.setdefault(wire.lower(), wire), header)
                field = definition.name
                if field in members:
                    raise ValueError(f"Duplicate response header field for {status}: {wire}")
                if field in fields and fields[field] != definition:
                    raise ValueError(f"Incompatible response header declarations: {wire}")
                fields[field] = definition
                members.append(field)
            responses[status] = tuple(members)
        op = operation["operationId"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", op) or keyword.iskeyword(op) or op in RUST_RESERVED:
            raise ValueError(f"Unsupported response header operation ID: {op}")
        name = camel(op) + "Headers"
        for generated in [name, *(name + camel(f.name) for f in fields.values()
                                  if f.enum is not None and f.enum_type is None)]:
            if generated.lower() in type_names:
                raise ValueError(f"Duplicate response header type: {generated}")
            type_names.add(generated.lower())
        result.append(RouteHeaders(
            operation["operationId"], name,
            tuple(fields.values()), tuple(responses.items()),
        ))
    return tuple(result)


def python_source(spec: dict, routes: Sequence[RouteHeaders] | None = None) -> str:
    routes = metadata(spec) if routes is None else routes
    declarations = []
    descriptors = []
    for route in routes:
        fields = []
        runtime_fields = []
        for item in route.fields:
            typ = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}[item.kind]
            if item.enum_type:
                typ = "_models." + item.enum_type
            elif item.enum is not None:
                typ = "Literal[" + ", ".join(repr(v) for v in item.enum) + "]"
            else:
                typ = "_builtins." + typ
            fields.append(render("models/header_field.template", name=item.name, type=typ))
            enum = "_models." + item.enum_type if item.enum_type else "None"
            runtime_fields.append(render(
                "models/header_descriptor.template", name=repr(item.name), wire=repr(item.wire),
                kind=repr(item.kind), enum=repr(item.enum), enum_type=enum, default=repr(item.default),
            ))
        declarations.append(render(
            "models/header_declaration.template", name=route.name,
            operation_id=repr(route.operation_id), fields="".join(fields),
        ))
        descriptors.append(render(
            "models/route_descriptor.template", operation_id=repr(route.operation_id), name=route.name,
            fields="".join(runtime_fields), responses=repr(dict(route.responses)),
        ))
    return render(
        "models/header_module.template", declarations="\n".join(declarations),
        exports=repr([route.name for route in routes]), descriptors="".join(descriptors),
        runtime=files("server_browser_codegen").joinpath("templates/models/response_headers.mustache").read_text(),
    )


def rust_source(spec: dict, routes: Sequence[RouteHeaders] | None = None) -> str:
    routes = metadata(spec) if routes is None else routes
    declarations = []
    for route in routes:
        fields = []
        initializers = []
        for item in route.fields:
            if item.enum_type:
                typ = "crate::" + item.enum_type
            elif item.enum is not None:
                typ = route.name + camel(item.name)
                declarations.append(render(
                    "rust/models/header_enum.template", name=typ,
                    variants="".join(render(
                        "rust/models/header_variant.template", literal=json.dumps(literal), index=str(index),
                    ) for index, literal in enumerate(item.enum)),
                ))
            else:
                typ = {"string": "String", "integer": "i64", "number": "f64", "boolean": "bool"}[item.kind]
            fields.append(render("rust/models/header_field.template", name=item.name, type=typ))
            statuses = [s for s, members in route.responses if item.name in members]
            explicit = [s for s, _ in route.responses if s != "default"]
            conditions = [f"status == {s}" for s in statuses if s != "default"]
            if "default" in statuses:
                conditions = [f"status != {s}" for s in explicit if s not in statuses]
                condition = " && ".join(conditions)
            else:
                condition = " || ".join(conditions)
            fallback = "None"
            if item.has_default:
                fallback = f"Some({json.dumps(json.dumps(item.default))})"
            parse = f"decode(&values({json.dumps(item.wire)}), {str(item.kind == 'string').lower()}, {fallback})"
            value = f"if {condition} {{ {parse} }} else {{ None }}" if condition else parse
            initializers.append(render("rust/models/header_initializer.template", name=item.name, value=value))
        declarations.append(render(
            "rust/models/header_declaration.template", name=route.name,
            fields="".join(fields), initializers="".join(initializers),
        ))
    return files("server_browser_codegen").joinpath("templates/rust/models/response_headers.mustache").read_text() + "\n" + "\n".join(declarations)
