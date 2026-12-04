"""Login da conta do Claude (via Claude Code de terminal)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

CREATE_NEW_CONSOLE = 0x00000010


def has_login(claude_dir: Path) -> bool:
    try:
        d = json.loads((Path(claude_dir) / ".credentials.json").read_text(encoding="utf-8"))
        return bool(d["claudeAiOauth"]["refreshToken"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def has_cli(which=shutil.which) -> bool:
    return which("claude") is not None


def start_login(which=shutil.which, popen=subprocess.Popen) -> bool:
    """Abre `claude auth login` num console novo (ele abre o navegador)."""
    exe = which("claude")
    if not exe:
        return False
    popen([exe, "auth", "login"], creationflags=CREATE_NEW_CONSOLE)
    return True
