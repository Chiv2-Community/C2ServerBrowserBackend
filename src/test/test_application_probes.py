"""Exercise the application startup embedded in release probes."""

import ast
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def test_wheel_smoke_application_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("STEAM_SESSION_FILE", str(tmp_path / "missing-session.json"))
    source = runpy.run_path(str(ROOT / "scripts/check_wheels.py"))["SMOKE"]
    # Run the real startup statements without requiring an isolated wheel install.
    statements = [
        node
        for node in ast.parse(source).body
        if (
            isinstance(node, ast.ImportFrom)
            and node.module == "server_browser_backend.main"
        )
        or (
            isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "app"
                for target in node.targets
            )
        )
    ]
    namespace = {}
    exec(
        compile(
            ast.Module(body=statements, type_ignores=[]),
            "<wheel-smoke-startup>",
            "exec",
        ),
        namespace,
    )
    app = namespace["app"]
    assert app.browser_api.game_join is None
    with TestClient(app) as client:
        assert client.get("/api/v1/servers").status_code == 200


def test_fastapi_compatibility_probe(tmp_path):
    source = runpy.run_path(str(ROOT / "scripts/check_compatibility.py"))["PROBE"]
    result = subprocess.run(
        [sys.executable, "-c", source, "fastapi"],
        cwd=ROOT,
        env={
            **os.environ,
            "CONFIG_DIR": str(tmp_path),
            "ADMIN_KEY": "fixed-admin",
            "DEBUG_MODE": "false",
            "STEAM_SESSION_FILE": str(tmp_path / "missing-session.json"),
            "PYTHONPATH": str(ROOT / "src"),
        },
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    records = json.loads(result.stdout)
    assert records["ipv4:register"]["status"] == 201
    assert records["jwks"]["status"] == 200
