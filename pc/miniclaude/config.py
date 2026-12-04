"""Configuração local (pc/config.toml)."""
from __future__ import annotations

import tomllib
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config.toml"
DEFAULTS = {"port": "", "account_connected": False}


def load_config(path: Path = DEFAULT_PATH) -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return cfg
    if isinstance(data.get("port"), str):
        cfg["port"] = data["port"]
    if isinstance(data.get("account_connected"), bool):
        cfg["account_connected"] = data["account_connected"]
    return cfg


def save_config(path: Path, cfg: dict) -> None:
    port = str(cfg.get("port", "")).replace("\\", "\\\\").replace('"', '\\"')
    connected = "true" if cfg.get("account_connected") else "false"
    Path(path).write_text(f'port = "{port}"\naccount_connected = {connected}\n', encoding="utf-8")
