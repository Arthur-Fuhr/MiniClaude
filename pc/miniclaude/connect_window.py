"""Janelinha "Conectar à sua conta do Claude?" (aparece no primeiro plug)."""
from __future__ import annotations

import sys

UI_FONT = "Segoe UI" if sys.platform == "win32" else "Sans"


def ask(has_claude_cli: bool) -> bool:
    import tkinter as tk

    result = {"connect": False}
    root = tk.Tk()
    root.title("MiniClaude conectado")
    root.attributes("-topmost", True)
    root.resizable(False, False)

    frame = tk.Frame(root, padx=24, pady=20)
    frame.pack()
    tk.Label(frame, text="MiniClaude conectado!", font=(UI_FONT, 13, "bold")).pack(anchor="w")
    tk.Label(frame, justify="left", wraplength=340, font=(UI_FONT, 10),
             text="Conectar à sua conta do Claude para ver o limite do plano "
                  "(5h e semanal) na telinha?").pack(anchor="w", pady=(8, 0))
    if not has_claude_cli:
        tk.Label(frame, justify="left", wraplength=340, fg="#A32D2D", font=(UI_FONT, 9),
                 text="Precisa do Claude Code de terminal (comando claude) instalado "
                      "para fazer o login.").pack(anchor="w", pady=(6, 0))

    buttons = tk.Frame(frame)
    buttons.pack(anchor="e", pady=(16, 0))

    def choose(value: bool):
        result["connect"] = value
        root.destroy()

    tk.Button(buttons, text="Agora não", width=11, command=lambda: choose(False)).pack(side="left", padx=(0, 8))
    tk.Button(buttons, text="Conectar", width=11, default="active",
              command=lambda: choose(True)).pack(side="left")
    root.protocol("WM_DELETE_WINDOW", lambda: choose(False))
    root.bind("<Return>", lambda e: choose(True))

    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}")
    root.lift()
    root.focus_force()
    root.mainloop()
    return result["connect"]
