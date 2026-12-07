"""Login da conta do Claude (via Claude Code de terminal) e as várias contas.

Cada conta é uma pasta de configuração do Claude Code (o jeito que a documentação
do Claude Code recomenda pra várias contas: CLAUDE_CONFIG_DIR):
- Conta 1: a pasta normal (~/.claude), a mesma do Claude Code do terminal.
- Conta 2, 3...: <pasta do MiniClaude>/contas/<n>, com login próprio, só do MiniClaude.
O MiniClaude só lê o login dessas pastas; nunca copia nem mostra o token.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import paths

CREATE_NEW_CONSOLE = 0x00000010
DEFAULT_ID = "1"


@dataclass(frozen=True)
class Profile:
    id: str
    claude_dir: Path    # onde fica o .credentials.json
    config_file: Path   # o .claude.json (tem o e-mail da conta)


def accounts_dir() -> Path:
    return paths.app_dir() / "contas"


def profiles(home: Path | None = None, base: Path | None = None, environ=None) -> list[Profile]:
    home = Path.home() if home is None else Path(home)
    base = accounts_dir() if base is None else Path(base)
    environ = os.environ if environ is None else environ
    override = environ.get("CLAUDE_CONFIG_DIR")
    if override:
        out = [Profile(DEFAULT_ID, Path(override), Path(override) / ".claude.json")]
    else:
        out = [Profile(DEFAULT_ID, home / ".claude", home / ".claude.json")]
    extra = []
    try:
        for d in base.iterdir():
            if d.is_dir() and d.name.isdigit() and int(d.name) >= 2:
                extra.append((int(d.name), d))
    except OSError:
        pass
    for n, d in sorted(extra):
        out.append(Profile(str(n), d, d / ".claude.json"))
    return out


def find_profile(items: list[Profile], profile_id: str) -> Profile:
    return next((p for p in items if p.id == profile_id), items[0])


def new_profile(base: Path | None = None) -> Profile:
    base = accounts_dir() if base is None else Path(base)
    base.mkdir(parents=True, exist_ok=True)
    used = [int(d.name) for d in base.iterdir() if d.is_dir() and d.name.isdigit()]
    n = max([1, *used]) + 1
    d = base / str(n)
    d.mkdir()
    return Profile(str(n), d, d / ".claude.json")


def has_login(claude_dir: Path) -> bool:
    try:
        d = json.loads((Path(claude_dir) / ".credentials.json").read_text(encoding="utf-8"))
        return bool(d["claudeAiOauth"]["refreshToken"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def email(p: Profile) -> str | None:
    """E-mail da conta, que o Claude Code grava no .claude.json ao fazer login."""
    try:
        d = json.loads(p.config_file.read_text(encoding="utf-8"))
        e = d["oauthAccount"]["emailAddress"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return e if isinstance(e, str) and e else None


def label(p: Profile) -> str:
    if not has_login(p.claude_dir):
        return f"Conta {p.id} (sem login)"
    e = email(p)
    return f"Conta {p.id} — {e}" if e else f"Conta {p.id}"


def short_name(p: Profile) -> str:
    """Nome curto pro aparelho (cabe na linha do menu): parte do e-mail antes do @."""
    e = email(p) if has_login(p.claude_dir) else None
    return e.split("@", 1)[0][:12] if e else f"Conta {p.id}"


def has_cli(which=shutil.which) -> bool:
    return which("claude") is not None


def start_login(profile: Profile, which=shutil.which, popen=subprocess.Popen, environ=None) -> bool:
    """Abre `claude auth login` num console novo (ele abre o navegador) pra essa conta."""
    exe = which("claude")
    if not exe:
        return False
    env = dict(os.environ if environ is None else environ)
    if profile.id != DEFAULT_ID:
        env["CLAUDE_CONFIG_DIR"] = str(profile.claude_dir)
    if sys.platform == "win32":
        popen([exe, "auth", "login"], creationflags=CREATE_NEW_CONSOLE, env=env)
    else:
        popen([*terminal_prefix(which), exe, "auth", "login"], env=env, start_new_session=True)
    return True


# terminais comuns do Linux e como mandar rodar um comando neles
_TERMINALS = (("x-terminal-emulator", "-e"), ("gnome-terminal", "--"), ("konsole", "-e"),
              ("xfce4-terminal", "-x"), ("kitty", ""), ("alacritty", "-e"), ("xterm", "-e"))


def terminal_prefix(which=shutil.which) -> list[str]:
    """Abre um terminal novo no Linux (o login precisa mostrar o link e esperar a pessoa)."""
    for name, flag in _TERMINALS:
        exe = which(name)
        if exe:
            return [exe, flag] if flag else [exe]
    return []
