"""Aprovar pelo aparelho: o Claude Code pede permissão (gancho PermissionRequest), o aparelho
mostra o pedido e o botão responde.

O gancho fica esperando a resposta (até WAIT_S). Sem aparelho conectado, ou sem resposta a
tempo, ou se a pessoa escolher "no PC", o gancho não decide nada e o Claude Code pergunta no
terminal como sempre. Pro aparelho vão só o nome da ferramenta e um resumo curto do pedido.
"""
from __future__ import annotations

import itertools
import logging
import os
import threading

from .protocol import perm_msg

log = logging.getLogger(__name__)

WAIT_S = 25          # quanto o gancho espera o botão (o timeout do gancho é maior: 30 s)
TEXT_MAX = 100  # 4 linhas de 25 letras na tela do aparelho
DECISIONS = ("allow", "deny")


def _ascii(s: str, n: int) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if 32 <= ord(ch) < 127)
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 3] + "..."


_QUESTIONS = {"Bash": "Rodar este comando?", "Edit": "Alterar este arquivo?",
              "MultiEdit": "Alterar este arquivo?", "Write": "Criar/gravar arquivo?",
              "NotebookEdit": "Alterar o notebook?", "Read": "Ler este arquivo?",
              "WebFetch": "Abrir este site?", "WebSearch": "Pesquisar na web?",
              "Agent": "Chamar um agente?", "Task": "Chamar um agente?"}


def question(tool: str) -> str:
    """Pergunta curta pra faixa de cima do aparelho (até 21 letras)."""
    q = _QUESTIONS.get(tool)
    if q:
        return q
    short = tool.split("__")[-1] if tool.startswith("mcp__") else tool
    return _ascii(f"Usar {short}?", 21)


def summary(event: dict) -> tuple[str, str]:
    """(ferramenta, resumo) do pedido, curtos e só com letras que o aparelho tem."""
    tool = str(event.get("tool_name") or "?")
    inp = event.get("tool_input") or {}
    if not isinstance(inp, dict):
        inp = {}
    if tool == "Bash":
        text = inp.get("command", "")
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit", "Read"):
        text = os.path.basename(str(inp.get("file_path") or inp.get("notebook_path") or ""))
    elif tool in ("WebFetch",):
        text = inp.get("url", "")
    elif tool == "WebSearch":
        text = inp.get("query", "")
    else:
        text = inp.get("description") or inp.get("command") or inp.get("prompt") or ""
        if not text:
            text = " ".join(f"{k}={v}" for k, v in list(inp.items())[:2])
    short_tool = tool.split("__")[-1] if tool.startswith("mcp__") else tool
    return _ascii(short_tool, 16), _ascii(text, TEXT_MAX)


class PermissionBroker:
    """Liga o pedido (thread do servidor HTTP) ao aparelho (thread do daemon)."""

    def __init__(self, connected=lambda: True, wait_s: float = WAIT_S):
        self._connected = connected
        self.wait_s = wait_s
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._waiting: dict[int, dict] = {}   # id -> {"ev": Event, "answer": str|None}
        self._outbox: list[bytes] = []

    def ask(self, event: dict) -> str | None:
        """Bloqueia até o botão responder. "allow" / "deny" ou None (decide no PC)."""
        if not self._connected():
            return None
        pid = next(self._ids) % 1000 or 1
        tool, text = summary(event)
        slot = {"ev": threading.Event(), "answer": None}
        with self._lock:
            self._waiting[pid] = slot
            self._outbox.append(perm_msg({"id": pid, "tool": tool, "txt": text,
                                          "q": question(str(event.get("tool_name") or "?")),
                                          "s": int(self.wait_s)}))
        log.info("permissão %d: %s pedida no aparelho", pid, tool)
        slot["ev"].wait(self.wait_s)
        with self._lock:
            self._waiting.pop(pid, None)
            answer = slot["answer"]
            if answer is None:  # ninguém respondeu: tira da tela
                self._outbox.append(perm_msg({"id": pid, "end": 1}))
        log.info("permissão %d: %s", pid, answer or "decidir no PC")
        return answer

    def on_device(self, msg: dict) -> None:
        """{"t":"perm","id":n,"a":"allow"|"deny"|"pc"}"""
        try:
            pid = int(msg.get("id"))
        except (TypeError, ValueError):
            return
        a = msg.get("a")
        with self._lock:
            slot = self._waiting.get(pid)
            if slot is None:
                return
            slot["answer"] = a if a in DECISIONS else None
            slot["ev"].set()

    def take_messages(self) -> list[bytes]:
        with self._lock:
            out, self._outbox = self._outbox, []
        return out
