"""The container starts installed wheels without uv or a source workspace."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/entrypoint.sh"
ROOT = SCRIPT.parent.parent


def test_real_entrypoint_exits_without_a_session(tmp_path):
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GAME_JOIN_") and key != "STEAM_SESSION_FILE"
    }
    environment.update(CONFIG_DIR=str(tmp_path), ADMIN_KEY="test-admin")
    result = subprocess.run(
        [
            sys.executable, "-m", "server_browser_backend",
            "--game-join-audience", "https://browser.example", "--port", "0",
        ],
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0


@pytest.mark.parametrize("configured", [False, True])
@pytest.mark.parametrize(
    "mode,factory",
    [
        ([], "create_default_app"),
        (["--admission-mode", "verified"], "create_default_app"),
        (["--admission-mode", "disabled"], "create_unvalidated_app"),
        (["--admission-mode", "self-signed"], "create_offline_admission_app"),
    ],
)
def test_entrypoint_passes_environment_and_extra_arguments_to_uvicorn(
    tmp_path, configured, mode, factory
):
    executable = tmp_path / "uvicorn"
    executable.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$GAME_JOIN_AUDIENCE"\nprintf "%s\\n" "$@"\n'
    )
    executable.chmod(0o755)
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("UVICORN_", "GAME_JOIN_"))
        and key != "STEAM_SESSION_FILE"
    }
    environment["PATH"] = str(tmp_path) + os.pathsep + environment["PATH"]
    environment["GAME_JOIN_VERIFIER_SESSION_TICKET"] = "test-session"
    environment["GAME_JOIN_AUDIENCE"] = "https://stale.example"
    settings = (
        {
            "UVICORN_HOST": "::",
            "UVICORN_PORT": "9090",
            "UVICORN_WORKERS": "2",
            "UVICORN_LOG_LEVEL": "debug",
            "UVICORN_KEEP_ALIVE": "9",
        }
        if configured
        else {}
    )
    environment.update(settings)

    result = subprocess.run(
        [
            "bash",
            str(SCRIPT),
            *mode,
            "--game-join-audience",
            "https://browser.example",
            "--limit-concurrency",
            "7",
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.splitlines() == [
        "https://browser.example",
        f"server_browser_backend.main:{factory}",
        "--factory",
        "--host",
        settings.get("UVICORN_HOST", "0.0.0.0"),
        "--port",
        settings.get("UVICORN_PORT", "8080"),
        "--workers",
        settings.get("UVICORN_WORKERS", "1"),
        "--log-level",
        settings.get("UVICORN_LOG_LEVEL", "info"),
        "--timeout-keep-alive",
        settings.get("UVICORN_KEEP_ALIVE", "5"),
        "--no-proxy-headers",
        "--limit-concurrency",
        "7",
    ]


@pytest.mark.parametrize("mode", [[], ["--admission-mode", "self-signed"]])
def test_audience_environment_does_not_replace_required_flag(mode):
    result = subprocess.run(
        [sys.executable, "-m", "server_browser_backend", *mode],
        env={**os.environ, "GAME_JOIN_AUDIENCE": "https://browser.example"},
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


def test_unknown_admission_mode_is_rejected():
    result = subprocess.run(
        [sys.executable, "-m", "server_browser_backend",
         "--admission-mode", "unknown", "--game-join-audience", "https://browser.example"],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 2


def test_disabled_admission_needs_no_audience(tmp_path):
    executable = tmp_path / "uvicorn"
    executable.write_text('#!/bin/sh\nprintf "%s" "$GAME_JOIN_AUDIENCE"\n')
    executable.chmod(0o755)
    result = subprocess.run(
        [sys.executable, "-m", "server_browser_backend", "--admission-mode", "disabled"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "GAME_JOIN_AUDIENCE": "https://stale.example",
        },
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert result.stdout == ""


@pytest.mark.parametrize("version", ["latest", "1.2.3"])
def test_docker_launcher_uses_published_image_and_entrypoint_defaults(
    tmp_path, version
):
    executable = tmp_path / "docker"
    executable.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    executable.chmod(0o755)
    result = subprocess.run(
        [
            "bash", str(ROOT / "run-in-docker.sh"), "-v", version, "-k", "test key",
            "--", "--game-join-audience", "https://browser.example",
        ],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.splitlines() == [
        "run",
        "-p",
        "8080:8080",
        "-e",
        "ADMIN_KEY=test key",
        "-e",
        "CONFIG_DIR=/config",
        "-v",
        f"{tmp_path}/config:/config",
        "-it",
        f"ghcr.io/chiv2-community/c2serverbrowserbackend:{version}",
        "--game-join-audience",
        "https://browser.example",
    ]
    assert (tmp_path / "config").is_dir()
