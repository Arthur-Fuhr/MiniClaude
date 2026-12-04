"""Janela "Apps do MiniClaude" (bandeja → Apps…): instalar e remover os apps opcionais."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable

from . import plugins
from .plugins import cs2_paths

log = logging.getLogger(__name__)

GREEN, RED, GRAY = "#1E7B34", "#A32D2D", "#555555"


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
    tk.Label(outer, text="Apps do MiniClaude", font=("Segoe UI", 14, "bold")).pack(anchor="w")
    tk.Label(outer, text="Os apps já vêm no MiniClaude. Instale os que quiser ver no aparelho.",
             font=("Segoe UI", 9), fg=GRAY).pack(anchor="w", pady=(2, 12))
    cards = tk.Frame(outer)
    cards.pack(fill="both")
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

    def open_cs2_dir():
        d = plugins.cs2_cfg_dir(cfg)
        if d is not None:
            os.startfile(d)

    def card(p: plugins.PluginInfo):
        installed, status = plugins.status(cfg, p.id)
        box = tk.Frame(cards, bd=1, relief="solid", padx=14, pady=10)
        box.pack(fill="x", pady=(0, 10))
        top = tk.Frame(box)
        top.pack(fill="x")
        tk.Label(top, text=p.name, font=("Segoe UI", 11, "bold")).pack(side="left")
        if installed:
            tk.Label(top, text="● instalado", fg=GREEN, font=("Segoe UI", 9)).pack(side="right")
        tk.Label(box, text=p.description, wraplength=400, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))
        tk.Label(box, text=status, wraplength=400, justify="left", fg=GRAY,
                 font=("Segoe UI", 9, "italic")).pack(anchor="w", pady=(4, 0))
        if p.id in feedback:
            text, color = feedback[p.id]
            tk.Label(box, text=text, wraplength=400, justify="left", fg=color,
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 0))
        if not p.optional:
            return
        buttons = tk.Frame(box)
        buttons.pack(anchor="e", pady=(8, 0))
        game_dir = plugins.cs2_cfg_dir(cfg) if p.id == "cs2" else None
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
    tk.Button(outer, text="Fechar", width=11, command=root.destroy).pack(anchor="e", pady=(4, 0))
    root.bind("<Escape>", lambda e: root.destroy())

    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 4}")
    root.lift()
    root.focus_force()
    root.after(400, lambda: root.attributes("-topmost", False))
    root.mainloop()
