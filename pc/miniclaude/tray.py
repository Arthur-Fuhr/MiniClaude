"""App da bandeja: ícone + menu, daemon numa thread e a janela "Conectar" no primeiro plug."""
from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path

from . import account, autostart, paths
from .app_state import apply_answer, should_ask
from .config import load_config, save_config

log = logging.getLogger(__name__)
CLAUDE_DIR = Path.home() / ".claude"


def _already_running_message() -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("MiniClaude", "O MiniClaude já está aberto (veja o ícone perto do relógio).")
        root.destroy()
    except Exception:
        pass


def run_tray() -> int:
    import pystray

    from .daemon import build_daemon
    from .hook_server import start_hook_server
    from .icon import make_icon
    from .usage_api import TokenStore

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S",
                        filename=str(paths.log_path()), encoding="utf-8")
    cfg = load_config()
    daemon = build_daemon(cfg, CLAUDE_DIR)
    try:
        start_hook_server(daemon.on_hook_event)
    except OSError:
        log.error("porta ocupada: o MiniClaude já está aberto")
        _already_running_message()
        return 1
    log.info("MiniClaude (bandeja) rodando")

    stop = threading.Event()
    asking = threading.Event()

    def daemon_loop():
        while not stop.is_set():
            daemon.safe_tick(time.monotonic())
            time.sleep(0.2)

    def connect_account():
        cfg["account_connected"] = True
        save_config(None, cfg)
        if not account.has_login(CLAUDE_DIR):
            account.start_login()  # abre o navegador; o TokenStore lê o login quando ele chegar
        daemon.set_token_getter(TokenStore(CLAUDE_DIR).get)
        log.info("conta do Claude conectada")

    def disconnect_account():
        cfg["account_connected"] = False
        save_config(None, cfg)
        daemon.set_token_getter(lambda: None)
        log.info("conta do Claude desconectada")

    def ask_flow():
        try:
            from .connect_window import ask
            connect = ask(account.has_cli())
            apply_answer(cfg, connect)
            save_config(None, cfg)
            if connect:
                connect_account()
        except Exception:
            log.exception("erro na janela Conectar")
        finally:
            asking.clear()

    def status_text(_item=None):
        st = daemon.status()
        if not st["connected"]:
            return "Aparelho: desconectado"
        h5 = "--" if st["h5"] is None else st["h5"]
        return f"Aparelho conectado · 5h {h5}%"

    def toggle_autostart(icon, item):
        if autostart.is_enabled():
            autostart.disable()
        else:
            from .setup_actions import launch_command
            autostart.enable(launch_command())

    def toggle_account(icon, item):
        if cfg["account_connected"]:
            disconnect_account()
        else:
            connect_account()

    def quit_app(icon, item):
        stop.set()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(status_text, None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(lambda i: "Desconectar conta do Claude" if cfg["account_connected"]
                         else "Conectar conta do Claude…", toggle_account),
        pystray.MenuItem("Iniciar com o Windows", toggle_autostart,
                         checked=lambda i: autostart.is_enabled()),
        pystray.MenuItem("Abrir log", lambda icon, item: os.startfile(paths.log_path())),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", quit_app),
    )
    icon = pystray.Icon("MiniClaude", make_icon(False), "MiniClaude", menu)

    def watcher():
        shown = None
        while not stop.is_set():
            st = daemon.status()
            if st["connected"] != shown:
                shown = st["connected"]
                icon.icon = make_icon(shown)
            icon.title = "MiniClaude — " + status_text()
            if should_ask(cfg, st["connected"]) and not asking.is_set():
                asking.set()
                threading.Thread(target=ask_flow, daemon=True).start()
            stop.wait(2)

    threading.Thread(target=daemon_loop, daemon=True).start()
    threading.Thread(target=watcher, daemon=True).start()
    icon.run()
    stop.set()
    return 0
