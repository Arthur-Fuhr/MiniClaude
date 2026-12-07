"""Configuração local (%APPDATA%\\MiniClaude\\config.toml)."""
from __future__ import annotations

import tomllib
from pathlib import Path

from . import paths

DEFAULTS = {"port": "", "account_connected": False, "account_asked": False, "active_account": "1",
            "plugins": [], "cs2_token": "", "cs2_dir": "",
            "discord_client_id": "", "discord_client_secret": "",
            "teams_client_id": "", "teams_tenant": "",
            "ha_url": "", "ha_token": "", "ha_entities": "", "ha_claude_light": ""}

_STR_KEYS = ("port", "cs2_token", "cs2_dir", "discord_client_id", "discord_client_secret",
             "teams_client_id", "teams_tenant",
             "ha_url", "ha_token", "ha_entities", "ha_claude_light")


def load_config(path: Path | None = None) -> dict:
    path = path or paths.config_path()
    cfg = dict(DEFAULTS)
    cfg["plugins"] = []
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return cfg
    for key in _STR_KEYS:
        if isinstance(data.get(key), str):
            cfg[key] = data[key]
    if isinstance(data.get("active_account"), str) and data["active_account"].isdigit():
        cfg["active_account"] = data["active_account"]
    for key in ("account_connected", "account_asked"):
        if isinstance(data.get(key), bool):
            cfg[key] = data[key]
    if isinstance(data.get("plugins"), list):
        cfg["plugins"] = [p for p in data["plugins"] if isinstance(p, str) and p.isalnum()]
    return cfg


def _q(s: str) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def save_config(path: Path | None, cfg: dict) -> None:
    path = path or paths.config_path()
    lines = [f"port = {_q(cfg.get('port', ''))}"]
    for key in ("account_connected", "account_asked"):
        lines.append(f"{key} = {'true' if cfg.get(key) else 'false'}")
    active = str(cfg.get("active_account", "1"))
    lines.append(f'active_account = "{active if active.isdigit() else "1"}"')
    plugins = [p for p in cfg.get("plugins", []) if isinstance(p, str) and p.isalnum()]
    lines.append("plugins = [" + ", ".join(_q(p) for p in plugins) + "]")
    for key in _STR_KEYS[1:]:
        lines.append(f"{key} = {_q(cfg.get(key, ''))}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
