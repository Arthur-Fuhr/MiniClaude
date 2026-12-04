"""Onde o MiniClaude guarda configuração e log: %APPDATA%\\MiniClaude."""
from __future__ import annotations

import os
from pathlib import Path


def app_dir() -> Path:
    override = os.environ.get("MINICLAUDE_HOME")
    if override:
        d = Path(override)
    else:
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        d = Path(base) / "MiniClaude"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_dir() / "config.toml"


def log_path() -> Path:
    return app_dir() / "miniclaude.log"
