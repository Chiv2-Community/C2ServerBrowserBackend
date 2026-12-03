#!/bin/bash
set -euo pipefail
uv sync --locked
exec uv run --locked python -m server_browser_backend "$@"
