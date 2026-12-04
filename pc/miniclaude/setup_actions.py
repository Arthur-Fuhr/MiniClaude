"""O que o instalador roda: `install` e `uninstall`."""
from __future__ import annotations

import sys
from pathlib import Path

from . import autostart, install_hooks


def launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pyw}" -m miniclaude tray'


def install() -> int:
    install_hooks.install_current()
    autostart.enable(launch_command())
    return 0


def uninstall() -> int:
    install_hooks.uninstall(install_hooks.SETTINGS)
    autostart.disable()
    return 0
