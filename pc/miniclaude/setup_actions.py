"""O que o instalador roda: `install` e `uninstall`."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from . import autostart, install_hooks

log = logging.getLogger(__name__)


def launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    if sys.platform != "win32":
        return f'"{sys.executable}" -m miniclaude tray'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pyw}" -m miniclaude tray'


def _steps(*steps) -> int:
    """Roda todos os passos mesmo se um falhar (ex.: settings.json quebrado à mão)."""
    ok = True
    for step in steps:
        try:
            step()
        except Exception:
            log.exception("passo do instalador falhou: %s", getattr(step, "__name__", step))
            ok = False
    return 0 if ok else 1


def install() -> int:
    return _steps(lambda: autostart.enable(launch_command()), install_hooks.install_current)


def remove_plugins() -> None:
    """Desinstalando o MiniClaude: apaga o que os plugins colocaram fora dele (ex.: o
    arquivo no CS2). A configuração fica, como o resto da pasta do MiniClaude."""
    from . import plugins
    from .config import load_config
    cfg = load_config()
    for pid in plugins.enabled_ids(cfg):
        plugins.uninstall(cfg, pid)


def uninstall() -> int:
    # o início com o Windows sai primeiro: se ficasse, o Windows tentaria abrir um exe apagado
    return _steps(autostart.disable, lambda: install_hooks.uninstall(install_hooks.SETTINGS),
                  remove_plugins)
