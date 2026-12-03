"""Verify drift detection without editing real generated sources."""
import os
import subprocess
import sys

import json
from pathlib import Path

import pytest
import yaml

from server_browser_codegen import generation
from server_browser_codegen.headers import metadata


def test_generated_drift_check_detects_missing_extra_and_edited_files(tmp_path):
    expected = tmp_path / "expected"
    actual = tmp_path / "actual"
    expected.mkdir()
    actual.mkdir()
    (expected / "model.py").write_text("generated\n")
    assert not generation.same_sources(expected, actual)
    (actual / "model.py").write_text("generated\n")
    assert generation.same_sources(expected, actual)
    (actual / "model.py").write_text("hand edit\n")
    assert not generation.same_sources(expected, actual)
    (actual / "model.py").write_text("generated\n")
    (actual / "extra.py").write_text("extra\n")
    assert not generation.same_sources(expected, actual)


@pytest.mark.parametrize(
    "reference", ["https://example.invalid/schema.json", "file:///etc/passwd"]
)
def test_codegen_rejects_external_references(reference):
    with pytest.raises(ValueError, match="local component"):
        generation.require_local_references({"schema": [{"$ref": reference}]})


def test_codegen_accepts_local_component_references():
    generation.require_local_references(
        {"schema": {"$ref": "#/components/schemas/LoginRequest"}}
    )


def test_generated_drift_check_ignores_build_resources(tmp_path):
    expected = tmp_path / "expected"
    actual = tmp_path / "actual"
    expected.mkdir()
    actual.mkdir()
    (expected / "contract.json").write_text("{}")
    (actual / "openapi.yaml").write_text("stale build output")
    assert generation.same_sources(expected, actual)


def test_generated_drift_check_ignores_bytecode_but_compares_nested_sources(tmp_path):
    expected = tmp_path / "expected"
    actual = tmp_path / "actual"
    for directory in (expected, actual):
        (directory / "models").mkdir(parents=True)
        (directory / "models/model.py").write_text("generated\n")
    (actual / "models/__pycache__").mkdir()
    (actual / "models/__pycache__/model.pyc").write_bytes(b"bytecode")
    assert generation.same_sources(expected, actual)
    (actual / "models/model.py").write_text("hand edit\n")
    assert not generation.same_sources(expected, actual)


def test_templates_are_scoped_to_their_output_package(tmp_path):
    config_path = generation.prepare_config({}, tmp_path, ())
    config = yaml.safe_load(config_path.read_text())
    templates = Path(config["templateDir"])
    assert {path.name for path in templates.iterdir() if path.is_dir()} == set(generation.PACKAGES)
    for name, declaration in config["files"].items():
        owner = name.split("/", 1)[0]
        assert (templates / name).is_file()
        assert declaration["destinationFilename"].startswith(
            f"src/server_browser_{owner}/"
        )
    for alias, source in generation.ENTRYPOINTS.items():
        assert (templates / alias).read_bytes() == (templates / source).read_bytes()


def test_prepare_config_annotates_only_the_staged_schema(tmp_path):
    operation = {"operationId": "example", "responses": {}}
    spec = {"paths": {"/example": {"get": operation}}}
    config = generation.prepare_config(spec, tmp_path / "with spaces", metadata(spec))
    schema = Path(yaml.safe_load(config.read_text())["inputSpec"])
    staged = yaml.safe_load(schema.read_text())["paths"]["/example"]["get"]
    assert staged == {**operation, "x-response-headers": "ExampleHeaders"}
    assert "x-response-headers" not in operation


def test_prepare_config_does_not_turn_presence_constraints_into_a_union(tmp_path):
    presence = {
        "type": "object",
        "properties": {"a": {"type": "array"}, "b": {"type": "string"}},
        "anyOf": [{"required": ["a"]}, {"required": ["b"]}],
    }
    union = {"anyOf": [{"$ref": "#/components/schemas/Presence"}]}
    spec = {"components": {"schemas": {"Presence": presence, "Union": union}}}
    config = generation.prepare_config(spec, tmp_path, ())
    schema = Path(yaml.safe_load(config.read_text())["inputSpec"])
    staged = yaml.safe_load(schema.read_text())["components"]["schemas"]
    assert "anyOf" in presence
    assert staged["Presence"] == {"type": "object", "properties": presence["properties"]}
    assert staged["Union"] == union


def test_cli_reports_a_missing_repository_contract(tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        generation.main(["--root", str(tmp_path), "--check"])
    assert error.value.code == 2
    assert "pass --root" in capsys.readouterr().err


def test_cli_passes_explicit_root_and_check_to_generation(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/chiv2-server-browser-api.yaml").write_text("{}")
    calls = []
    monkeypatch.setattr(
        generation, "generate", lambda root, check: calls.append((root, check))
    )
    generation.main(["--root", str(tmp_path), "--check", "--language", "python"])
    assert calls == [(tmp_path.resolve(), True)]


@pytest.fixture
def generator_output(tmp_path):
    for name in generation.PACKAGES:
        package = tmp_path / f"src/server_browser_{name}"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
    models = tmp_path / "src/server_browser_models"
    (models / "models").mkdir()
    (models / "models/example.py").write_text("value = 1\n\n")
    (models / "models/extra_models.py").write_text("discard this generator placeholder")
    (models / "main.py").write_text("discard this example application")
    (models / "apis").mkdir()
    (models / "apis/__init__.py").write_text("")
    (models / "apis/example_api_base.py").write_text("class Interface: pass\n\n")
    (models / "apis/example_api.py").write_text("def create_router(): pass\n\n")
    return tmp_path


def test_prepare_packages_partitions_and_normalizes_generator_output(generator_output):
    generation.prepare_packages(
        generator_output, {"openapi": "3.0.3"}, "openapi: 3.0.3\n", ()
    )
    source = generator_output / "src"
    models = source / "server_browser_models"
    assert not (models / "main.py").exists()
    assert not (models / "models/extra_models.py").exists()
    assert not (models / "apis").exists()
    assert (models / "models/example.py").read_text() == "value = 1\n"
    assert json.loads((models / "contract.json").read_text()) == {"openapi": "3.0.3"}
    assert (models / "openapi.yaml").read_text() == "openapi: 3.0.3\n"
    for name, filename in (
        ("server", "example_api_base.py"),
        ("fastapi", "example_api.py"),
    ):
        apis = source / f"server_browser_{name}/apis"
        assert {path.name for path in apis.iterdir()} == {"__init__.py", filename}
        assert (apis / "__init__.py").read_text() == ""
        assert (apis / filename).read_text().endswith("pass\n")
    for name in generation.PACKAGES:
        assert (source / f"server_browser_{name}/py.typed").read_text() == ""


def test_prepare_packages_rejects_invalid_generated_python(generator_output):
    (generator_output / "src/server_browser_client/client.py").write_text("def broken(")
    with pytest.raises(SyntaxError):
        generation.prepare_packages(generator_output, {}, "{}", ())


def test_generated_fastapi_import_without_framework_header_extension(tmp_path):
    contract = Path("assets/chiv2-server-browser-api.yaml")
    _, spec = generation.load_contract(Path(__file__).resolve().parents[4])
    del spec["x-framework-response-headers"]
    spec["paths"]["/api/v1/servers"]["get"]["responses"]["200"]["headers"].update({
        "X-Str": {"schema": {"type": "string"}},
        "X-Models": {"schema": {"type": "boolean"}},
        "X-Policy": {"$ref": "#/components/headers/PlayFabValidation"},
    })
    (tmp_path / contract.parent).mkdir()
    (tmp_path / contract).write_text(yaml.safe_dump(spec))
    generation.generate(tmp_path)
    paths = [tmp_path / f"sdk/python/server-browser-{name}/src" for name in generation.PACKAGES]
    subprocess.run(
        [sys.executable, "-c", """
from pathlib import Path
import server_browser_fastapi.runtime as runtime
import server_browser_models.response_headers as headers
from typing import get_type_hints
from server_browser_models.models import PlayFabValidation
assert all(Path(module.__file__).is_relative_to(Path.cwd()) for module in (runtime, headers))
hints = get_type_hints(headers.GetServersHeaders)
assert hints["str"] == str | None and hints["models"] == bool | None
assert hints["policy"] == PlayFabValidation | None
message = {"type": "http.response.start", "status": 200, "headers": []}
runtime.apply_framework_headers(message, headers.FrameworkResponseHeaders())
assert message["headers"] == []
"""],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, paths))},
        check=True,
    )
