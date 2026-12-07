"""Onde o MiniClaude guarda configuração e log.

Windows: %APPDATA%\\MiniClaude. Linux: $XDG_CONFIG_HOME/MiniClaude (~/.config/MiniClaude).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    override = os.environ.get("MINICLAUDE_HOME")
    if override:
        d = Path(override)
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        d = Path(base) / "MiniClaude"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        d = Path(base) / "MiniClaude"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_dir() / "config.toml"


def log_path() -> Path:
    return app_dir() / "miniclaude.log"


def open_path(path) -> None:
    """Abre um arquivo ou pasta no programa padrão do sistema."""
    if sys.platform == "win32":
        os.startfile(path)
    else:
        import subprocess
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
