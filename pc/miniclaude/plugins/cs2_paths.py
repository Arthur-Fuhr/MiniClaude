"""Onde fica a pasta cfg do CS2 e o arquivo de Game State Integration do MiniClaude.

O CS2 lê todo `gamestate_integration_*.cfg` da pasta `game/csgo/cfg` ao abrir e passa a
mandar o estado do jogo (JSON por HTTP) para o endereço do arquivo. É o recurso oficial da
Valve; não lê memória do jogo.
"""
from __future__ import annotations

import re
from pathlib import Path

CS2_APP_ID = "730"
CFG_NAME = "gamestate_integration_miniclaude.cfg"
GSI_PORT = 47778
CFG_SUBDIR = Path("steamapps", "common", "Counter-Strike Global Offensive", "game", "csgo", "cfg")


LINUX_STEAM_DIRS = (Path(".steam", "steam"), Path(".local", "share", "Steam"),
                    Path(".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
                    Path("snap", "steam", "common", ".local", "share", "Steam"))


def linux_steam_path(home: Path | None = None) -> Path | None:
    """Pasta da Steam no Linux: normal, Flatpak ou Snap (None se não tiver Steam)."""
    home = Path.home() if home is None else Path(home)
    for rel in LINUX_STEAM_DIRS:
        p = home / rel
        if (p / "steamapps").is_dir():
            return p.resolve()
    return None


def steam_path() -> Path | None:
    """Pasta da Steam pelo registro do Windows ou pelas pastas do Linux (None se não tiver)."""
    try:
        import winreg
    except ImportError:
        return linux_steam_path()
    for root, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam",
                             "InstallPath")):
        try:
            with winreg.OpenKey(root, key) as k:
                value, _ = winreg.QueryValueEx(k, name)
        except OSError:
            continue
        if value:
            return Path(value)
    return None


def library_paths(vdf_text: str) -> list[tuple[Path, set[str]]]:
    """Bibliotecas da Steam (pasta, ids dos jogos) do libraryfolders.vdf."""
    libs: list[tuple[Path, set[str]]] = []
    for block in re.split(r'\n\s*"\d+"\s*\n\s*\{', vdf_text)[1:]:
        m = re.search(r'"path"\s+"([^"]*)"', block)
        if not m:
            continue
        path = Path(m.group(1).replace("\\\\", "\\"))
        apps = set()
        a = re.search(r'"apps"\s*\{([^}]*)\}', block)
        if a:
            apps = set(re.findall(r'"(\d+)"\s+"', a.group(1)))
        libs.append((path, apps))
    return libs


def find_cfg_dir(steam: Path | None = None) -> Path | None:
    """Pasta cfg do CS2, ou None se o jogo não estiver instalado (ou não achar)."""
    steam = steam if steam is not None else steam_path()
    if steam is None:
        return None
    candidates = [steam]
    try:
        vdf = (steam / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8",
                                                                      errors="replace")
        libs = library_paths(vdf)
        # primeiro a biblioteca que diz ter o CS2, depois as outras
        candidates = ([p for p, apps in libs if CS2_APP_ID in apps]
                      + [p for p, apps in libs if CS2_APP_ID not in apps] + [steam])
    except OSError:
        pass
    for lib in candidates:
        cfg = lib / CFG_SUBDIR
        if cfg.is_dir():
            return cfg
    return None


def looks_like_cfg_dir(path: Path) -> bool:
    """Pasta escolhida à mão parece a cfg do CS2? (aceita a pasta do jogo também)."""
    return path.is_dir() and (path.name.lower() == "cfg" and path.parent.name.lower() == "csgo")


def normalize_chosen_dir(path: Path) -> Path | None:
    """A pessoa escolheu a pasta do jogo (ou a cfg): devolve a cfg, ou None."""
    for p in (path, path / "game" / "csgo" / "cfg", path / "csgo" / "cfg", path / "cfg"):
        if looks_like_cfg_dir(p):
            return p
    return None


def cfg_text(token: str, port: int = GSI_PORT) -> str:
    return f'''"MiniClaude"
{{
  "uri" "http://127.0.0.1:{port}"
  "timeout" "1.0"
  "buffer" "0.1"
  "throttle" "0.1"
  "heartbeat" "5.0"
  "auth"
  {{
    "token" "{token}"
  }}
  "data"
  {{
    "provider" "1"
    "map" "1"
    "map_round_wins" "0"
    "round" "1"
    "player_id" "1"
    "player_state" "1"
    "player_match_stats" "1"
    "phase_countdowns" "1"
  }}
}}
'''


def write_cfg(cfg_dir: Path, token: str, port: int = GSI_PORT) -> Path:
    path = Path(cfg_dir) / CFG_NAME
    path.write_text(cfg_text(token, port), encoding="utf-8")
    return path


def remove_cfg(cfg_dir: Path) -> bool:
    """Apaga só o arquivo do MiniClaude. True se apagou."""
    path = Path(cfg_dir) / CFG_NAME
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
