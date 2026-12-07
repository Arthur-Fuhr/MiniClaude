"""Instala (ou remove) os ganchos do MiniClaude no settings.json do Claude Code.

Preserva tudo o que já existe e faz backup antes de escrever.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

EVENTS = ("UserPromptSubmit", "Stop", "Notification", "SessionEnd", "PermissionRequest")
# PermissionRequest espera o botão do aparelho (permissão 25 s, cada pergunta 30 s): precisa de mais tempo que os outros
TIMEOUTS = {"PermissionRequest": 120}
MARKER = "miniclaude.hook"
MARKERS = ("miniclaude.hook", "miniclaude-hook")  # dev (python -m) e exe instalado
SETTINGS = Path.home() / ".claude" / "settings.json"


def _is_ours(entry: dict) -> bool:
    return any(m in str(h.get("command", "")) for h in entry.get("hooks", []) for m in MARKERS)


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
            {"hooks": [{"type": "command", "command": command,
                        "timeout": TIMEOUTS.get(ev, 5)}]})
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


def hook_command(exe: str, frozen: bool = False) -> str:
    if frozen:
        # instalado: o gancho é o miniclaude-hook.exe ao lado do MiniClaude.exe
        return '"' + os.path.join(os.path.dirname(exe), "miniclaude-hook.exe") + '"'
    # dev: -P não põe a pasta da sessão no import path (um repo com miniclaude/hook.py não roda código aqui)
    return f'"{exe}" -P -m {MARKER}'


def install_current() -> None:
    install(SETTINGS, hook_command(sys.executable, frozen=getattr(sys, "frozen", False)))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--uninstall" in argv:
        uninstall(SETTINGS)
        print(f"Ganchos do MiniClaude removidos de {SETTINGS}")
    else:
        install_current()
        print(f"Ganchos do MiniClaude instalados em {SETTINGS} (backup criado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
