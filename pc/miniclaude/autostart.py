"""Iniciar com o Windows: valor MiniClaude na chave Run do usuário (HKCU)."""
from __future__ import annotations

import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "MiniClaude"


def enable(command: str, key: str | None = None) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as k:
        winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command)


def disable(key: str | None = None) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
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
