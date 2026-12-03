"""Generated from OpenAPI. DO NOT EDIT; run uv run server-browser-codegen."""
from __future__ import annotations

from enum import Enum
from pydantic import Field
from typing import Any, Dict, List, Optional, Union

from server_browser_models.runtime import WireModel

class PolicyExposure(str, Enum):

    X_MINUS_PLAY_FAB_MINUS_VALIDATION = 'X-PlayFab-Validation'
