"""Janela "Apps do MiniClaude" (bandeja → Apps…): instalar e remover os apps opcionais."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Callable

from . import plugins
from .plugins import cs2_paths

log = logging.getLogger(__name__)

GREEN, RED, GRAY = "#1E7B34", "#A32D2D", "#555555"
UI_FONT = "Segoe UI" if sys.platform == "win32" else "Sans"
FONT, FONT_BOLD = (UI_FONT, 9), (UI_FONT, 9, "bold")


def show(cfg: dict, on_change: Callable[[], None]) -> None:
    """Abre a janela e só volta quando ela fecha. on_change: salvar e aplicar (chamado depois
    de cada instalar/remover)."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.title("Apps do MiniClaude")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    outer = tk.Frame(root, padx=22, pady=18)
    outer.pack(fill="both")
    tk.Label(outer, text="Apps do MiniClaude", font=(UI_FONT, 14, "bold")).pack(anchor="w")
    tk.Label(outer, text="Os apps já vêm no MiniClaude. Instale os que quiser ver no aparelho.",
             font=(UI_FONT, 9), fg=GRAY).pack(anchor="w", pady=(2, 12))
    # lista com rolagem: com muitos apps a janela passaria da altura da tela
    tk.Button(outer, text="Fechar", width=11, command=root.destroy).pack(side="bottom", anchor="e",
                                                                        pady=(8, 0))
    area = tk.Frame(outer)
    area.pack(fill="both", expand=True)
    canvas = tk.Canvas(area, highlightthickness=0, bd=0)
    bar = tk.Scrollbar(area, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    cards = tk.Frame(canvas)
    canvas.create_window((0, 0), window=cards, anchor="nw")

    def fit(_=None):
        canvas.configure(scrollregion=canvas.bbox("all"))
        h = min(cards.winfo_reqheight(), int(root.winfo_screenheight() * 0.65))
        canvas.configure(width=cards.winfo_reqwidth(), height=h)

    cards.bind("<Configure>", fit)

    def wheel(e):
        if getattr(e, "num", None) == 4:
            canvas.yview_scroll(-3, "units")
        elif getattr(e, "num", None) == 5:
            canvas.yview_scroll(3, "units")
        elif e.delta:
            canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_all(seq, wheel)
    feedback = {}  # id do plugin -> (texto, cor) da última ação

    def act(pid: str, fn):
        try:
            text = fn()
            feedback[pid] = (text, GREEN)
        except plugins.PluginError as e:
            feedback[pid] = (str(e), RED)
        except Exception as e:  # não deixa a janela morrer
            log.exception("erro no app %s", pid)
            feedback[pid] = (f"Deu erro: {e}", RED)
        try:
            on_change()
        except Exception:
            log.exception("erro salvando os apps")
        render()

    def choose_cs2_dir():
        start = os.environ.get("ProgramFiles(x86)", "C:\\")
        picked = filedialog.askdirectory(parent=root, initialdir=start,
                                         title="Pasta do Counter-Strike Global Offensive")
        if not picked:
            return
        d = cs2_paths.normalize_chosen_dir(Path(picked))
        if d is None:
            feedback["cs2"] = ("Essa pasta não parece a do CS2. Escolha a pasta "
                               "“Counter-Strike Global Offensive”.", RED)
            render()
            return
        act("cs2", lambda: plugins.install(cfg, "cs2", cfg_dir=d))

    def discord_setup():
        """Passo a passo pra criar o app pessoal no Discord e colar Client ID e Secret."""
        import webbrowser
        from .plugins.discord import PORTAL_URL, REDIRECT_URI

        win = tk.Toplevel(root)
        win.title("Configurar o Discord")
        win.resizable(False, False)
        win.transient(root)
        f = tk.Frame(win, padx=20, pady=16)
        f.pack(fill="both")
        steps = ("1. Abra o Developer Portal do Discord (botão abaixo) e clique em "
                 "“New Application”. Pode chamar de MiniClaude.\n"
                 "2. No menu OAuth2, copie o Client ID. Clique em “Reset Secret” e copie o "
                 "Client Secret.\n"
                 f"3. Ainda em OAuth2, em Redirects, adicione {REDIRECT_URI} e salve.\n"
                 "4. Cole os dois aqui e clique em Guardar. Depois, Instalar.\n\n"
                 "O app é só seu (você é o dono, então não precisa de aprovação do Discord). "
                 "O Secret fica só neste PC, nunca vai pro aparelho.")
        tk.Label(f, text=steps, wraplength=420, justify="left", font=(UI_FONT, 9)
                 ).pack(anchor="w")
        tk.Button(f, text="Abrir o Developer Portal", command=lambda: webbrowser.open(PORTAL_URL)
                  ).pack(anchor="w", pady=(8, 10))
        tk.Label(f, text="Client ID", font=(UI_FONT, 9, "bold")).pack(anchor="w")
        cid = tk.Entry(f, width=50)
        cid.insert(0, cfg.get("discord_client_id", ""))
        cid.pack(anchor="w")
        tk.Label(f, text="Client Secret", font=(UI_FONT, 9, "bold")).pack(anchor="w",
                                                                            pady=(6, 0))
        sec = tk.Entry(f, width=50, show="•")
        sec.insert(0, cfg.get("discord_client_secret", ""))
        sec.pack(anchor="w")
        err = tk.Label(f, text="", fg=RED, wraplength=420, justify="left", font=(UI_FONT, 9))
        err.pack(anchor="w", pady=(6, 0))

        def save():
            try:
                text = plugins.set_discord_credentials(cfg, cid.get(), sec.get())
            except plugins.PluginError as e:
                err.config(text=str(e))
                return
            win.destroy()
            act("discord", lambda: text)

        tk.Button(f, text="Guardar", width=11, default="active", command=save
                  ).pack(anchor="e", pady=(8, 0))
        win.grab_set()

    def teams_setup():
        """Passo a passo pra registrar o app pessoal no Azure e colar o client ID."""
        import webbrowser
        from .plugins.teams import PORTAL_URL

        win = tk.Toplevel(root)
        win.title("Configurar o Teams")
        win.resizable(False, False)
        win.transient(root)
        f = tk.Frame(win, padx=20, pady=16)
        f.pack(fill="both")
        steps = ("1. Abra o portal do Entra ID (botão abaixo) com a conta de trabalho e clique "
                 "em “New registration”. Nome: MiniClaude. Em “Supported account types”, "
                 "escolha só a sua organização. Clique em Register.\n"
                 "2. Copie o “Application (client) ID” e o “Directory (tenant) ID”.\n"
                 "3. Em Authentication, ligue “Allow public client flows” e salve.\n"
                 "4. Em API permissions → Add a permission → Microsoft Graph → Delegated, "
                 "marque Presence.Read, Calendars.Read e Chat.Read.\n"
                 "5. Cole os IDs aqui, Guardar e depois Instalar.\n\n"
                 "Se no login aparecer “precisa de aprovação do administrador”, a sua empresa "
                 "não deixa autorizar apps sozinho: peça ao TI pra aprovar o app MiniClaude.")
        tk.Label(f, text=steps, wraplength=440, justify="left", font=FONT).pack(anchor="w")
        tk.Button(f, text="Abrir o portal do Azure", command=lambda: webbrowser.open(PORTAL_URL)
                  ).pack(anchor="w", pady=(8, 10))
        tk.Label(f, text="Application (client) ID", font=FONT_BOLD).pack(anchor="w")
        cid = tk.Entry(f, width=50)
        cid.insert(0, cfg.get("teams_client_id", ""))
        cid.pack(anchor="w")
        tk.Label(f, text="Directory (tenant) ID", font=FONT_BOLD).pack(anchor="w", pady=(6, 0))
        ten = tk.Entry(f, width=50)
        ten.insert(0, cfg.get("teams_tenant", ""))
        ten.pack(anchor="w")
        err = tk.Label(f, text="", fg=RED, wraplength=440, justify="left", font=FONT)
        err.pack(anchor="w", pady=(6, 0))

        def save():
            try:
                text = plugins.set_teams_config(cfg, cid.get(), ten.get())
            except plugins.PluginError as e:
                err.config(text=str(e))
                return
            win.destroy()
            act("teams", lambda: text)

        tk.Button(f, text="Guardar", width=11, default="active", command=save
                  ).pack(anchor="e", pady=(8, 0))
        win.grab_set()

    def ha_setup():
        """Endereço e token do Home Assistant (+ quais aparelhos e a luz do Claude, opcionais)."""
        win = tk.Toplevel(root)
        win.title("Configurar a Casa (Home Assistant)")
        win.resizable(False, False)
        win.transient(root)
        f = tk.Frame(win, padx=20, pady=16)
        f.pack(fill="both")
        steps = ("1. Endereço do seu Home Assistant, como você abre no navegador "
                 "(ex.: http://homeassistant.local:8123).\n"
                 "2. No Home Assistant: clique no seu nome (canto de baixo) → Segurança → "
                 "Tokens de acesso de longa duração → Criar token. Nome: MiniClaude. Copie.\n"
                 "3. Opcional: quais aparelhos mostrar (entity_id separados por vírgula). Em "
                 "branco, ele mostra luzes, tomadas, cenas e sensores de temperatura.\n"
                 "4. Opcional: a luz que muda de cor com o Claude (ex.: light.escritorio).\n\n"
                 "O token fica só neste PC, nunca vai pro aparelho.")
        tk.Label(f, text=steps, wraplength=460, justify="left", font=FONT).pack(anchor="w")
        fields = {}
        for key, label, secret in (("ha_url", "Endereço", False), ("ha_token", "Token", True),
                                   ("ha_entities", "Aparelhos (opcional)", False),
                                   ("ha_claude_light", "Luz do Claude (opcional)", False)):
            tk.Label(f, text=label, font=FONT_BOLD).pack(anchor="w", pady=(8, 0))
            e = tk.Entry(f, width=56, show="•" if secret else "")
            e.insert(0, cfg.get(key, ""))
            e.pack(anchor="w")
            fields[key] = e
        err = tk.Label(f, text="", fg=RED, wraplength=460, justify="left", font=FONT)
        err.pack(anchor="w", pady=(6, 0))

        def save():
            try:
                text = plugins.set_ha_config(cfg, fields["ha_url"].get(), fields["ha_token"].get(),
                                             fields["ha_entities"].get(),
                                             fields["ha_claude_light"].get())
            except plugins.PluginError as e:
                err.config(text=str(e))
                return
            win.destroy()
            act("homeassistant", lambda: text)

        tk.Button(f, text="Guardar", width=11, default="active", command=save
                  ).pack(anchor="e", pady=(8, 0))
        win.grab_set()

    def open_cs2_dir():
        d = plugins.cs2_cfg_dir(cfg)
        if d is not None:
            paths.open_path(d)

    def card(p: plugins.PluginInfo):
        installed, status = plugins.status(cfg, p.id)
        box = tk.Frame(cards, bd=1, relief="solid", padx=14, pady=10)
        box.pack(fill="x", pady=(0, 10))
        top = tk.Frame(box)
        top.pack(fill="x")
        tk.Label(top, text=p.name, font=(UI_FONT, 11, "bold")).pack(side="left")
        if installed:
            tk.Label(top, text="● instalado", fg=GREEN, font=(UI_FONT, 9)).pack(side="right")
        tk.Label(box, text=p.description, wraplength=400, justify="left",
                 font=(UI_FONT, 9)).pack(anchor="w", pady=(4, 0))
        tk.Label(box, text=status, wraplength=400, justify="left", fg=GRAY,
                 font=(UI_FONT, 9, "italic")).pack(anchor="w", pady=(4, 0))
        if p.id in feedback:
            text, color = feedback[p.id]
            tk.Label(box, text=text, wraplength=400, justify="left", fg=color,
                     font=(UI_FONT, 9, "bold")).pack(anchor="w", pady=(4, 0))
        if not p.optional:
            return
        buttons = tk.Frame(box)
        buttons.pack(anchor="e", pady=(8, 0))
        game_dir = plugins.cs2_cfg_dir(cfg) if p.id == "cs2" else None
        setups = {"discord": discord_setup, "teams": teams_setup, "homeassistant": ha_setup}
        if p.id in setups:
            tk.Button(buttons, text="Configurar…", command=setups[p.id]
                      ).pack(side="left", padx=(0, 8))
        if p.id == "cs2" and game_dir is None:
            tk.Button(buttons, text="Escolher pasta do CS2…", command=choose_cs2_dir
                      ).pack(side="left", padx=(0, 8))
        if installed:
            if p.id == "cs2" and game_dir is not None:
                if not (game_dir / cs2_paths.CFG_NAME).exists():
                    tk.Button(buttons, text="Reinstalar", width=11,
                              command=lambda: act("cs2", lambda: plugins.install(cfg, "cs2"))
                              ).pack(side="left", padx=(0, 8))
                tk.Button(buttons, text="Abrir pasta", command=open_cs2_dir
                          ).pack(side="left", padx=(0, 8))
            tk.Button(buttons, text="Remover", width=11,
                      command=lambda: act(p.id, lambda: plugins.uninstall(cfg, p.id))
                      ).pack(side="left")
        elif not (p.id == "cs2" and game_dir is None):
            tk.Button(buttons, text="Instalar", width=11, default="active",
                      command=lambda: act(p.id, lambda: plugins.install(cfg, p.id))
                      ).pack(side="left")

    def render():
        for w in cards.winfo_children():
            w.destroy()
        for p in plugins.PLUGINS:
            card(p)

    render()
    root.update_idletasks()
    fit()
    root.bind("<Escape>", lambda e: root.destroy())

    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 4}")
    root.lift()
    root.focus_force()
    root.after(400, lambda: root.attributes("-topmost", False))
    root.mainloop()
