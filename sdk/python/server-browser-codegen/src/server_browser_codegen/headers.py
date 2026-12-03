"""Small shared, status-aware response-header code generation."""

from __future__ import annotations

import json
import keyword
import re
from importlib.resources import files


def resolve(spec: dict, value: dict) -> dict:
    seen = set()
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
    return value


def camel(name: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in name.split("_"))


def field_name(wire: str) -> str:
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", wire.removeprefix("X-"))
    name = name.replace("-", "_").lower()
    if not name.isidentifier() or keyword.iskeyword(name) or name in {"type", "match", "self"}:
        raise ValueError(f"Unsupported response header field: {wire}")
    return name


def metadata(spec: dict) -> list[dict]:
    result = []
    paths = list(spec.get("paths", {}).values())
    if "x-framework-response-headers" in spec:
        paths.append({"get": {"operationId": "framework_response", "responses": {
            "default": {"headers": spec["x-framework-response-headers"]},
        }}})
    for path in paths:
        for method, operation in path.items():
            if method not in {"get", "post", "put", "delete", "patch", "head", "options"}:
                continue
            fields: dict[str, dict] = {}
            responses = {}
            for status, response in operation["responses"].items():
                status = str(status)
                if status != "default" and not re.fullmatch(r"[1-5][0-9]{2}", status):
                    raise ValueError("Unsupported response header status selector")
                members = []
                for wire, header in resolve(spec, response).get("headers", {}).items():
                    header = resolve(spec, header)
                    if set(header) - {"description", "schema", "required", "deprecated", "style", "explode", "example", "examples"}:
                        raise ValueError(f"Unsupported response header declaration: {wire}")
                    if header.get("style", "simple") != "simple" or header.get("explode", False):
                        raise ValueError("Unsupported response header serialization")
                    schema = resolve(spec, header.get("schema", {}))
                    if set(schema) - {"type", "enum", "default", "description", "title", "example"}:
                        raise ValueError(f"Unsupported response header schema: {wire}")
                    if schema.get("type") not in {"string", "integer", "number", "boolean"}:
                        raise ValueError(f"Unsupported response header type: {wire}")
                    typ = schema["type"]
                    if "enum" in schema and (typ != "string" or not all(isinstance(v, str) for v in schema["enum"])):
                        raise ValueError("Only string response header enums are supported")
                    if "enum" in schema and not schema["enum"]:
                        raise ValueError("Response header enums must not be empty")
                    if "default" in schema:
                        default = schema["default"]
                        valid = {
                            "string": isinstance(default, str),
                            "integer": type(default) is int and -(2**63) <= default < 2**63,
                            "number": type(default) in (int, float),
                            "boolean": type(default) is bool,
                        }[typ]
                        if not valid:
                            raise ValueError("Response header default has the wrong type")
                    if "default" in schema and schema.get("enum") and schema["default"] not in schema["enum"]:
                        raise ValueError("Response header default must be an enum member")
                    field = field_name(wire)
                    reference = header["schema"].get("$ref")
                    while reference:
                        target = spec
                        for part in reference.removeprefix("#/").split("/"):
                            target = target[part.replace("~1", "/").replace("~0", "~")]
                        if "$ref" not in target:
                            break
                        reference = target["$ref"]
                    enum_type = reference.rsplit("/", 1)[1] if reference and "enum" in schema else None
                    definition = {"field": field, "wire": wire.lower(), "schema": schema, "enum_type": enum_type}
                    if field in fields and fields[field] != definition:
                        raise ValueError(f"Incompatible response header declarations: {wire}")
                    fields[field] = definition
                    members.append(field)
                responses[status] = members
            result.append({"id": operation["operationId"], "name": camel(operation["operationId"]) + "Headers", "fields": fields, "responses": responses})
    return result


def python_source(spec: dict) -> str:
    routes = metadata(spec)
    lines = ['"""Generated HTTP metadata; not JSON body models."""', "from dataclasses import dataclass", "from enum import Enum", "import json", "import math", "from typing import Any, Callable, ClassVar, Literal", "from . import models", "",
             "class ResponseHeaders:", '    """Typed metadata accepted by the generated server encoder."""',
             "    operation_id: ClassVar[str]", ""]
    for route in routes:
        lines += ["@dataclass(frozen=True)", f"class {route['name']}(ResponseHeaders):",
                  f"    operation_id: ClassVar[str] = {route['id']!r}"]
        for field, item in route["fields"].items():
            schema = item["schema"]
            typ = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}[schema["type"]]
            if item["enum_type"]:
                typ = "models." + item["enum_type"]
            elif "enum" in schema:
                typ = "Literal[" + ", ".join(repr(v) for v in schema["enum"]) + "]"
            lines.append(f"    {field}: {typ} | None = None")
        if not route["fields"]:
            lines.append("    pass")
        lines.append("")
    lines += ["__all__ = " + repr([route["name"] for route in routes]), ""]
    lines += [files("server_browser_codegen").joinpath("templates/models/response_headers.mustache").read_text(), "", "_ROUTES: dict[str, Any] = {"]
    for route in routes:
        fields = []
        for field, item in route["fields"].items():
            enum = "models." + item["enum_type"] if item["enum_type"] else "None"
            fields.append(f"{field!r}: ({item['wire']!r}, {item['schema']!r}, {enum})")
        lines.append(f"    {route['id']!r}: ({route['name']}, {{{', '.join(fields)}}}, {route['responses']!r}),")
    return "\n".join(lines + ["}", ""])


def rust_source(spec: dict) -> str:
    lines = [files("server_browser_codegen").joinpath("templates/rust/models/response_headers.mustache").read_text()]
    for route in metadata(spec):
        for field, item in route["fields"].items():
            schema = item["schema"]
            if "enum" in schema and not item["enum_type"]:
                item["enum_type"] = route["name"] + camel(field)
                lines += ["#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]", f"pub enum {item['enum_type']} {{"]
                for index, literal in enumerate(schema["enum"]):
                    lines += [f"#[serde(rename = {json.dumps(literal)})]", f"Value{index},"]
                lines.append("}")
                item["local_enum"] = True
        lines += ["#[derive(Debug, Clone)]", f"pub struct {route['name']} {{"]
        for field, item in route["fields"].items():
            typ = item["enum_type"] or {"string": "String", "integer": "i64", "number": "f64", "boolean": "bool"}[item["schema"]["type"]]
            if item["enum_type"] and not item.get("local_enum"):
                typ = "crate::" + typ
            item["rust_type"] = typ
            lines.append(f"pub {field}: Option<{typ}>,")
        lines += ["}", f"impl {route['name']} {{", "pub fn from_headers<F>(status: u16, mut values: F) -> Self where F: FnMut(&str) -> Vec<String> {", "let _ = (&status, &mut values);", "Self {"]
        for field, item in route["fields"].items():
            statuses = [s for s, members in route["responses"].items() if field in members]
            explicit = [s for s in route["responses"] if s != "default"]
            conditions = [f"status == {s}" for s in statuses if s != "default"]
            if "default" in statuses:
                conditions = [f"status != {s}" for s in explicit if s not in statuses]
                condition = " && ".join(conditions)
            else:
                condition = " || ".join(conditions)
            schema = item["schema"]
            fallback = "None"
            if "default" in schema:
                fallback = f"Some({json.dumps(json.dumps(schema['default']))})"
            parse = f"decode(&values({json.dumps(item['wire'])}), {str(schema['type'] == 'string').lower()}, {fallback})"
            lines.append(f"{field}: if {condition} {{ {parse} }} else {{ None }}," if condition else f"{field}: {parse},")
        lines += ["}", "}", "}"]
    return "\n".join(lines) + "\n"
