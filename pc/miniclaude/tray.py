"""App da bandeja: ícone + menu, daemon numa thread e a janela "Conectar" no primeiro plug."""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
from pathlib import Path

from . import __version__, account, autostart, paths, plugins
from .app_state import apply_answer, should_ask
from .config import load_config, save_config

log = logging.getLogger(__name__)
CLAUDE_DIR = Path.home() / ".claude"
AUTOSTART_LABEL = "Iniciar com o Windows" if sys.platform == "win32" else "Iniciar com o sistema"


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

    def active():
        return account.find_profile(account.profiles(), cfg["active_account"])

    daemon = build_daemon(cfg, CLAUDE_DIR, active().claude_dir)
    try:
        start_hook_server(daemon.on_hook_event, on_permission=daemon.permissions.ask)
    except OSError:
        log.error("porta ocupada: o MiniClaude já está aberto")
        _already_running_message()
        return 1
    log.info("MiniClaude (bandeja) rodando")

    from .daemon import LockedLink
    daemon.link = LockedLink(daemon.link)  # a bomba do CS2 é mandada de outra thread
    host = plugins.PluginHost(cfg)
    if plugins.heal(cfg):
        save_config(None, cfg)
    host.apply()
    daemon.plugins = host
    from .updater import CHECK_EVERY_S, Updater
    updater = Updater()
    daemon.updater = updater  # firmware do aparelho: confere a cada conexão
    apps_open = threading.Event()

    def apps_changed():
        save_config(None, cfg)
        host.apply()
        daemon._next_beat = None  # manda a lista de apps pro aparelho já

    def apps_flow():
        try:
            from .plugins_window import show
            show(cfg, apps_changed)
        except Exception:
            log.exception("erro na janela Apps")
        finally:
            apps_open.clear()

    def open_apps(icon=None, item=None):
        if not apps_open.is_set():
            apps_open.set()
            threading.Thread(target=apps_flow, daemon=True).start()

    stop = threading.Event()
    asking = threading.Event()

    def plugin_loop():  # bomba do CS2 vai pro aparelho assim que o jogo avisa
        while not stop.is_set():
            host.wait(0.25)
            daemon.pump_plugins(time.monotonic())

    def daemon_loop():
        while not stop.is_set():
            daemon.safe_tick(time.monotonic())
            time.sleep(0.2)

    def connect_account():
        cfg["account_connected"] = True
        save_config(None, cfg)
        prof = active()
        if not account.has_login(prof.claude_dir):
            account.start_login(prof)  # abre o navegador; o TokenStore lê o login quando ele chegar
        daemon.set_token_getter(TokenStore(prof.claude_dir).get)
        log.info("conta do Claude conectada (conta %s)", prof.id)

    def use_profile(prof):
        """Troca a conta mostrada no aparelho (o Claude Code do terminal não muda)."""
        cfg["active_account"] = prof.id
        cfg["account_connected"] = True
        save_config(None, cfg)
        if not account.has_login(prof.claude_dir):
            account.start_login(prof)
        daemon.switch_account(TokenStore(prof.claude_dir).get)
        log.info("trocou para a conta %s", prof.id)

    def device_accounts():
        items = [(p.id, account.short_name(p)) for p in account.profiles()]
        return items, (active().id if cfg["account_connected"] else None)

    def device_use_account(pid):
        prof = next((p for p in account.profiles() if p.id == pid), None)
        if prof is not None:
            use_profile(prof)

    daemon.accounts = device_accounts
    daemon.on_account_request = device_use_account

    def pick_account(prof):
        def action(icon, item):
            try:
                use_profile(prof)
            except Exception:
                log.exception("erro trocando de conta")
            icon.update_menu()
        return action

    def add_account(icon, item):
        if not account.has_cli():
            log.warning("comando claude não encontrado: não dá pra entrar em outra conta")
            return
        try:
            empty = next((p for p in account.profiles()[1:]
                          if not account.has_login(p.claude_dir)), None)
            use_profile(empty or account.new_profile())  # abre o navegador pra entrar na conta nova
        except Exception:
            log.exception("erro adicionando conta")
        icon.update_menu()

    def account_items():
        items = [pystray.MenuItem(account.label(p), pick_account(p), radio=True,
                                  checked=(lambda i, pid=p.id: cfg["account_connected"]
                                           and active().id == pid))
                 for p in account.profiles()]
        return (*items, pystray.Menu.SEPARATOR,
                pystray.MenuItem("Adicionar outra conta…", add_account))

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

    def check_updates(icon=None, item=None):
        threading.Thread(target=lambda: updater.check_pc(force=True), daemon=True).start()

    def update_loop():  # programa do PC: ao abrir (depois de 1 min) e a cada 6 h
        if stop.wait(60):
            return
        while True:
            try:
                updater.check_pc()
            except Exception:
                log.exception("atualizador: erro")
            if stop.wait(CHECK_EVERY_S):
                return

    def quit_app(icon, item):
        stop.set()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(status_text, None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(lambda i: "Desconectar conta do Claude" if cfg["account_connected"]
                         else "Conectar conta do Claude…", toggle_account),
        pystray.MenuItem("Trocar conta", pystray.Menu(account_items)),
        pystray.MenuItem("Apps…", open_apps),
        pystray.MenuItem(AUTOSTART_LABEL, toggle_autostart,
                         checked=lambda i: autostart.is_enabled()),
        pystray.MenuItem("Abrir log", lambda icon, item: paths.open_path(paths.log_path())),
        pystray.MenuItem(lambda i: f"Procurar atualizações (versão {__version__})", check_updates),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", quit_app),
    )
    icon = pystray.Icon("MiniClaude", make_icon(False), "MiniClaude", menu)

    def watcher():
        shown = None
        labels = None
        rounds = 0
        while not stop.is_set():
            rounds += 1
            if rounds % 30 == 0 and plugins.heal(cfg):  # CS2 instalado depois / arquivo sumiu
                save_config(None, cfg)
            now_labels = [account.label(p) for p in account.profiles()]
            if now_labels != labels:  # o login terminou no navegador: mostra o e-mail no menu
                if labels is not None:
                    icon.update_menu()
                labels = now_labels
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
    threading.Thread(target=plugin_loop, daemon=True).start()
    threading.Thread(target=watcher, daemon=True).start()
    threading.Thread(target=update_loop, daemon=True).start()
    icon.run()
    stop.set()
    host.stop()
    return 0
