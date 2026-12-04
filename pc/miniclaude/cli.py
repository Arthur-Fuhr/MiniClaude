"""Ponto de entrada único: python -m miniclaude <comando> (ou MiniClaude.exe <comando>)."""
from __future__ import annotations

import sys

HELP = """uso: miniclaude [comando]

  tray            ícone na bandeja + programa (padrão no instalado)
  run             programa pelo terminal (padrão em dev)
  hook            gancho do Claude Code (lê o evento do stdin)
  install         instala os ganchos e o início com o Windows
  uninstall       remove os ganchos e o início com o Windows
  install-hooks   só os ganchos (--uninstall pra remover)
  fake-sender     manda dados de exemplo pro aparelho
  plugin          apps opcionais: plugin list | install <id> | uninstall <id>
"""


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    default = "tray" if getattr(sys, "frozen", False) else "run"
    cmd, rest = (argv[0], argv[1:]) if argv and not argv[0].startswith("-") else (default, argv)

    if cmd == "hook":
        from . import hook
        hook.main()
        return 0
    if cmd == "run":
        from .daemon import main as run
        return run(rest)
    if cmd == "tray":
        from .tray import run_tray
        return run_tray()
    if cmd == "install-hooks":
        from .install_hooks import main as ih
        return ih(rest)
    if cmd in ("install", "uninstall"):
        from .setup_actions import install, uninstall
        return install() if cmd == "install" else uninstall()
    if cmd == "plugin":
        from .plugin_cli import main as pc
        return pc(rest)
    if cmd == "fake-sender":
        from .fake_sender import main as fs
        return fs(rest)
    print(HELP)
    return 0 if cmd in ("help", "-h", "--help") else 2
