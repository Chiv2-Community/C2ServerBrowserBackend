#!/bin/bash
set -euo pipefail

exec python -m server_browser_backend "$@"
