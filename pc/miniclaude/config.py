"""Configuração local (%APPDATA%\\MiniClaude\\config.toml)."""
from __future__ import annotations

import tomllib
from pathlib import Path

from . import paths

DEFAULTS = {"port": "", "account_connected": False, "account_asked": False}


def load_config(path: Path | None = None) -> dict:
    path = path or paths.config_path()
    cfg = dict(DEFAULTS)
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return cfg
    if isinstance(data.get("port"), str):
        cfg["port"] = data["port"]
    for key in ("account_connected", "account_asked"):
        if isinstance(data.get(key), bool):
            cfg[key] = data[key]
    return cfg


def save_config(path: Path | None, cfg: dict) -> None:
    path = path or paths.config_path()
    port = str(cfg.get("port", "")).replace("\\", "\\\\").replace('"', '\\"')
    lines = [f'port = "{port}"']
    for key in ("account_connected", "account_asked"):
        lines.append(f"{key} = {'true' if cfg.get(key) else 'false'}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
