"""Paths for bundled read-only resources and per-user writable data."""

from __future__ import annotations

import os
from pathlib import Path
import sys


def resource_root() -> Path:
    """Return the directory containing bundled assets or the source project."""

    bundle_root = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and bundle_root:
        return Path(bundle_root)
    return Path(__file__).resolve().parents[3]


def user_data_directory() -> Path:
    """Return the Windows per-user application data directory."""

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data)
    else:
        base = Path.home() / "AppData" / "Local"
    return base / "NutritionExpertSystem"
