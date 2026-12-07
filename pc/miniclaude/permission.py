"""Aprovar pelo aparelho: o Claude Code pede permissão (gancho PermissionRequest), o aparelho
mostra o pedido e o botão responde. As perguntas de múltipla escolha do Claude (AskUserQuestion)
passam pelo mesmo gancho e podem ser respondidas no aparelho também.

O gancho fica esperando a resposta (até WAIT_S). Sem aparelho conectado, ou sem resposta a
tempo, ou se a pessoa escolher "no PC", o gancho não decide nada e o Claude Code pergunta no
terminal como sempre. Pro aparelho vão só o nome da ferramenta e um resumo curto do pedido.
"""
from __future__ import annotations

import itertools
import logging
import os
import threading

from .protocol import ask_msg, perm_msg

log = logging.getLogger(__name__)

WAIT_S = 25          # quanto um pedido de permissão espera o botão
ASK_WAIT_S = 30      # quanto cada pergunta de múltipla escolha espera (o gancho espera até 120 s)
QUESTION_MAX = 60
OPT_MAX = 20
MAX_OPTS = 4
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
              "Agent": "Chamar um agente?", "Task": "Chamar um agente?",
              "ExitPlanMode": "Aprovar o plano?"}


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
    elif tool == "ExitPlanMode":
        # o plano é markdown: tira os # e * e mostra o começo
        import re
        text = re.sub(r"[#*`>_-]+", " ", str(inp.get("plan", "")))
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


def ask_items(q: dict) -> tuple[str, str, bool, list[str]]:
    """(pergunta, título, várias?, opções) de uma pergunta do AskUserQuestion, pro aparelho."""
    opts = [_ascii((o or {}).get("label", "?"), OPT_MAX) for o in (q.get("options") or [])]
    return (_ascii(q.get("question", ""), QUESTION_MAX), _ascii(q.get("header", ""), 12),
            bool(q.get("multiSelect")), opts[:MAX_OPTS])


class PermissionBroker:
    """Liga o pedido (thread do servidor HTTP) ao aparelho (thread do daemon)."""

    def __init__(self, connected=lambda: True, wait_s: float = WAIT_S,
                 ask_wait_s: float = ASK_WAIT_S):
        self._connected = connected
        self.wait_s = wait_s
        self.ask_wait_s = ask_wait_s
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._waiting: dict[int, dict] = {}   # id -> {"ev": Event, "msg": dict|None}
        self._outbox: list[bytes] = []

    def _new_id(self) -> int:
        return next(self._ids) % 1000 or 1

    def _wait(self, pid: int, msg: bytes, wait_s: float, end: bytes) -> dict | None:
        """Manda msg ao aparelho e espera a resposta com esse id (None = tempo acabou)."""
        slot = {"ev": threading.Event(), "msg": None}
        with self._lock:
            self._waiting[pid] = slot
            self._outbox.append(msg)
        slot["ev"].wait(wait_s)
        with self._lock:
            self._waiting.pop(pid, None)
            if slot["msg"] is None:  # ninguém respondeu: tira da tela
                self._outbox.append(end)
        return slot["msg"]

    def ask(self, event: dict):
        """Bloqueia até o botão responder. Devolve "allow" / "deny", {"answers": {...}} (pergunta
        de múltipla escolha respondida) ou None (decide no PC)."""
        if not self._connected():
            return None
        if event.get("tool_name") == "AskUserQuestion":
            return self._ask_questions(event)
        pid = self._new_id()
        tool, text = summary(event)
        log.info("permissão %d: %s pedida no aparelho", pid, tool)
        msg = self._wait(pid, perm_msg({"id": pid, "tool": tool, "txt": text,
                                        "q": question(str(event.get("tool_name") or "?")),
                                        "s": int(self.wait_s)}),
                         self.wait_s, perm_msg({"id": pid, "end": 1}))
        answer = msg.get("a") if msg else None
        answer = answer if answer in DECISIONS else None
        log.info("permissão %d: %s", pid, answer or "decidir no PC")
        return answer

    def _ask_questions(self, event: dict):
        """Uma pergunta por vez no aparelho. Qualquer "no PC" ou tempo esgotado: None."""
        qs = (event.get("tool_input") or {}).get("questions") or []
        if not qs:
            return None
        answers = {}
        for i, q in enumerate(qs):
            text, header, multi, opts = ask_items(q)
            labels = [(o or {}).get("label", "") for o in (q.get("options") or [])][:MAX_OPTS]
            if not opts:
                return None
            pid = self._new_id()
            log.info("pergunta %d (%d/%d) no aparelho", pid, i + 1, len(qs))
            msg = self._wait(pid, ask_msg({"id": pid, "i": i + 1, "n": len(qs), "q": text,
                                           "h": header, "m": 1 if multi else 0, "o": opts,
                                           "s": int(self.ask_wait_s)}),
                             self.ask_wait_s, ask_msg({"id": pid, "end": 1}))
            picked = msg.get("a") if msg else None
            if not isinstance(picked, list) or not picked:
                log.info("pergunta %d: responder no PC", pid)
                return None
            chosen = [labels[k] for k in picked if isinstance(k, int) and 0 <= k < len(labels)]
            if not chosen:
                return None
            answers[q.get("question", "")] = chosen if multi else chosen[0]
        log.info("perguntas respondidas no aparelho")
        return {"answers": answers}

    def on_device(self, msg: dict) -> None:
        """{"t":"perm","id":n,"a":"allow"|"deny"|"pc"} ou {"t":"ask","id":n,"a":[0,2]|"pc"}"""
        try:
            pid = int(msg.get("id"))
        except (TypeError, ValueError):
            return
        with self._lock:
            slot = self._waiting.get(pid)
            if slot is None:
                return
            slot["msg"] = msg
            slot["ev"].set()

    def take_messages(self) -> list[bytes]:
        with self._lock:
            out, self._outbox = self._outbox, []
        return out
