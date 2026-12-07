"""Atualiza sozinho o programa do PC e o firmware do aparelho a partir das releases do GitHub.

- Programa do PC: ao abrir e a cada 6 h, confere a última release. Se for mais nova, baixa o
  instalador (Windows: MiniClaude-Setup.exe; Linux: MiniClaude-linux.tar.gz) e roda em
  modo silencioso. O instalador fecha este programa e abre o novo.
- Firmware: ao conectar, o PC pergunta a versão ao aparelho ("ping" -> "hello"). Se for mais
  velha que a da release, ou se ninguém responder (ESP32 vazio ou com outro programa), baixa
  miniclaude-firmware.bin e grava pela própria USB (esptool).

Só lê do GitHub público; nada é enviado.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from . import __version__

log = logging.getLogger(__name__)

REPO = "Arthur-Fuhr/MiniClaude"
LATEST_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
FW_ASSET = "miniclaude-firmware.bin"
LINUX_ASSET = "MiniClaude-linux.tar.gz"
WINDOWS_ASSET = "MiniClaude-Setup.exe"
CHECK_EVERY_S = 6 * 3600
HELLO_WAIT_S = 8       # sem "hello" nesse tempo depois do ping: aparelho não identificado
FLASH_BAUD = "460800"


def parse_version(v) -> tuple[int, ...] | None:
    """"v0.5.0" / "0.5" -> (0, 5, 0). None se não for versão."""
    s = str(v or "").strip().lstrip("vV")
    try:
        parts = tuple(int(x) for x in s.split("."))
    except ValueError:
        return None
    return parts + (0,) * (3 - len(parts)) if parts else None


def is_newer(remote, local) -> bool:
    r, l = parse_version(remote), parse_version(local)
    return r is not None and (l is None or r > l)


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "MiniClaude",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def _download(url: str, dest: Path) -> Path:
    req = urllib.request.Request(url, headers={"User-Agent": "MiniClaude"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    return dest


class Release:
    def __init__(self, data: dict):
        self.version = str(data.get("tag_name") or "")
        self.assets = {a.get("name"): a.get("browser_download_url")
                       for a in data.get("assets") or [] if a.get("name")}

    def url(self, name: str) -> str | None:
        return self.assets.get(name)


def installed_linux_venv() -> Path | None:
    """Pasta do venv quando roda do instalador Linux (~/.local/share/MiniClaude/venv)."""
    exe = Path(sys.executable)
    venv = exe.parent.parent
    return venv if venv.name == "venv" and venv.parent.name == "MiniClaude" else None


def can_update_pc() -> bool:
    if sys.platform == "win32":
        return bool(getattr(sys, "frozen", False))  # instalado pelo Setup.exe
    return installed_linux_venv() is not None        # instalado pelo install.sh


class Updater:
    def __init__(self, get_json=_get_json, download=_download, clock=time.monotonic,
                 flasher=None, pc_installer=None):
        self._get = get_json
        self._download = download
        self.clock = clock
        self._flash = flasher or flash_firmware
        self._install_pc = pc_installer or run_pc_installer
        self._release: Release | None = None
        self._checked_at: float | None = None
        self._lock = threading.Lock()
        self.busy = False      # gravando o firmware: o daemon não mexe na porta
        self.status = ""       # pra bandeja: "Atualizado", "Versão 0.6.0 instalando..."

    # ----- release -----

    def latest(self, force: bool = False) -> Release | None:
        now = self.clock()
        with self._lock:
            if not force and self._checked_at is not None and now - self._checked_at < CHECK_EVERY_S:
                return self._release
            self._checked_at = now
        try:
            rel = Release(self._get(LATEST_URL))
        except Exception as e:
            log.info("atualizador: não consegui ver a última versão (%s)", e)
            return self._release
        with self._lock:
            self._release = rel
        return rel

    # ----- programa do PC -----

    def check_pc(self, force: bool = False) -> bool:
        """Se houver versão nova do programa, baixa e roda o instalador. True se começou."""
        rel = self.latest(force)
        if rel is None or not is_newer(rel.version, __version__):
            self.status = f"Atualizado (versão {__version__})"
            return False
        if not can_update_pc():
            log.info("atualizador: versão %s disponível (rodando em modo dev, não atualizo)",
                     rel.version)
            self.status = f"Versão {rel.version} disponível"
            return False
        name = WINDOWS_ASSET if sys.platform == "win32" else LINUX_ASSET
        url = rel.url(name)
        if not url:
            log.warning("atualizador: a release %s não tem %s", rel.version, name)
            return False
        log.info("atualizador: instalando o programa %s", rel.version)
        self.status = f"Instalando a versão {rel.version}..."
        dest = Path(tempfile.mkdtemp(prefix="miniclaude-upd-")) / name
        try:
            self._download(url, dest)
            self._install_pc(dest)
        except Exception:
            log.exception("atualizador: a instalação do programa falhou")
            self.status = "A atualização falhou (veja o log)"
            return False
        return True

    # ----- firmware -----

    def firmware_needed(self, device_fw) -> str | None:
        """URL do firmware a gravar, ou None. device_fw None = aparelho não respondeu."""
        rel = self.latest()
        if rel is None or not rel.url(FW_ASSET):
            return None
        if device_fw is not None and not is_newer(rel.version, device_fw):
            return None
        return rel.url(FW_ASSET)

    def update_firmware(self, port: str, url: str, release_port, reopen_port) -> bool:
        """Baixa e grava. release_port()/reopen_port() soltam e pegam a porta de volta."""
        self.busy = True
        try:
            dest = Path(tempfile.mkdtemp(prefix="miniclaude-fw-")) / FW_ASSET
            self._download(url, dest)
            release_port()
            time.sleep(0.5)
            log.info("atualizador: gravando o firmware em %s", port)
            self._flash(port, dest)
            log.info("atualizador: firmware gravado")
            return True
        except Exception:
            log.exception("atualizador: gravar o firmware falhou")
            return False
        finally:
            reopen_port()
            self.busy = False


def flash_firmware(port: str, path: Path) -> None:
    """Grava a imagem completa (bootloader + partições + app) no endereço 0x0."""
    import esptool
    args = ["--chip", "esp32", "--port", port, "--baud", FLASH_BAUD,
            "write_flash", "0x0", str(path)]
    try:
        esptool.main(args)
    except SystemExit as e:  # o esptool sai com SystemExit
        if e.code not in (0, None):
            raise RuntimeError(f"esptool saiu com {e.code}") from e


def run_pc_installer(path: Path) -> None:
    """Roda o instalador baixado, separado deste programa (ele fecha este e abre o novo)."""
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([str(path), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                         creationflags=flags, close_fds=True)
        return
    out = path.parent / "src"
    with tarfile.open(path) as tar:
        tar.extractall(out, filter="data")
    script = next(out.rglob("packaging/linux/install.sh"))
    log_path = path.parent / "install.log"
    subprocess.Popen(["bash", str(script)], stdout=open(log_path, "wb"),
                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     start_new_session=True, env={**os.environ, "MINICLAUDE_UPDATE": "1"})
