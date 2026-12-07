"""Iniciar com o sistema.

Windows: valor MiniClaude na chave Run do usuário (HKCU).
Linux: arquivo miniclaude.desktop em ~/.config/autostart (padrão XDG, vale pro GNOME, KDE...).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "MiniClaude"


def desktop_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart" / "miniclaude.desktop"


def desktop_text(command: str) -> str:
    return ("[Desktop Entry]\nType=Application\nName=MiniClaude\n"
            "Comment=Mostra o uso do Claude Code no MiniClaude\n"
            f"Exec={command}\nIcon=miniclaude\nTerminal=false\n"
            "X-GNOME-Autostart-enabled=true\n")


if sys.platform == "win32":
    import winreg

    def enable(command: str, key: str | None = None) -> None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as k:
            winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command)

    def disable(key: str | None = None) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, VALUE)
        except FileNotFoundError:
            pass

    def is_enabled(key: str | None = None) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as k:
                winreg.QueryValueEx(k, VALUE)
                return True
        except FileNotFoundError:
            return False

else:
    # aqui `key` é o caminho do .desktop (os testes usam um arquivo temporário)
    def _path(key: str | None) -> Path:
        return Path(key) if key else desktop_file()

    def enable(command: str, key: str | None = None) -> None:
        p = _path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(desktop_text(command), encoding="utf-8")

    def disable(key: str | None = None) -> None:
        try:
            _path(key).unlink()
        except FileNotFoundError:
            pass

    def is_enabled(key: str | None = None) -> bool:
        return _path(key).is_file()
