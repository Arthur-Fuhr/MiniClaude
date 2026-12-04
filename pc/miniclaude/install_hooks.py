"""Instala (ou remove) os ganchos do MiniClaude no settings.json do Claude Code.

Preserva tudo o que já existe e faz backup antes de escrever.
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

EVENTS = ("UserPromptSubmit", "Stop", "Notification")
MARKER = "miniclaude.hook"
SETTINGS = Path.home() / ".claude" / "settings.json"


def _is_ours(entry: dict) -> bool:
    return any(MARKER in str(h.get("command", "")) for h in entry.get("hooks", []))


def unmerge_hooks(settings: dict) -> dict:
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return settings
    for ev in list(hooks):
        if isinstance(hooks[ev], list):
            hooks[ev] = [e for e in hooks[ev] if not (isinstance(e, dict) and _is_ours(e))]
            if not hooks[ev]:
                del hooks[ev]
    if not hooks:
        del settings["hooks"]
    return settings


def merge_hooks(settings: dict, command: str) -> dict:
    settings = unmerge_hooks(settings)
    hooks = settings.setdefault("hooks", {})
    for ev in EVENTS:
        hooks.setdefault(ev, []).append(
            {"hooks": [{"type": "command", "command": command, "timeout": 5}]})
    return settings


def _write(path: Path, settings: dict) -> None:
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, path.with_name(f"{path.name}.bak-{stamp}"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def install(path: Path, command: str) -> None:
    _write(path, merge_hooks(_read(path), command))


def uninstall(path: Path) -> None:
    _write(path, unmerge_hooks(_read(path)))


def hook_command(python_exe: str) -> str:
    # -P: não põe a pasta da sessão no import path (um repo com miniclaude/hook.py não roda código aqui)
    return f'"{python_exe}" -P -m {MARKER}'


def main() -> int:
    if "--uninstall" in sys.argv:
        uninstall(SETTINGS)
        print(f"Ganchos do MiniClaude removidos de {SETTINGS}")
    else:
        install(SETTINGS, hook_command(sys.executable))
        print(f"Ganchos do MiniClaude instalados em {SETTINGS} (backup criado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
