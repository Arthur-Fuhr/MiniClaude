"""O que o Claude está fazendo agora: a última ferramenta usada, lida do transcript."""
from __future__ import annotations

import json
import os
import re

from .alerts import display_text

MAX = 21  # largura de uma linha no OLED (fonte 6x12)
TAIL = 256 * 1024  # na primeira leitura só o fim importa (transcripts chegam a centenas de MB)


def _basename(path) -> str:
    parts = [p for p in re.split(r"[\\/]", str(path or "")) if p]
    return parts[-1] if parts else "?"


def describe_tool(name: str, inp: dict) -> str:
    inp = inp if isinstance(inp, dict) else {}
    if name in ("Bash", "PowerShell"):
        text = inp.get("description") or f"Rodando {inp.get('command', '')}"
    elif name in ("Edit", "Write", "NotebookEdit", "MultiEdit"):
        text = f"Editando {_basename(inp.get('file_path') or inp.get('notebook_path'))}"
    elif name == "Read":
        text = f"Lendo {_basename(inp.get('file_path'))}"
    elif name in ("Agent", "Task"):
        text = f"Ajudante: {inp.get('description', '')}"
    elif name.startswith("mcp__"):
        text = name.split("__")[-1]
    else:
        text = name
    return display_text(" ".join(str(text).split()))[:MAX].rstrip()


class ActivityReader:
    """Lê só os bytes novos de cada transcript e lembra a última ferramenta usada."""

    def __init__(self, tail: int = TAIL):
        self.tail = tail
        self._offsets: dict[str, int] = {}
        self._last: dict[str, str] = {}

    def forget(self, transcript_path) -> None:
        """Nova mensagem do usuário: a ação do turno anterior não vale mais."""
        if not isinstance(transcript_path, str) or not transcript_path:
            return
        self._last.pop(transcript_path, None)
        try:
            self._offsets[transcript_path] = os.path.getsize(transcript_path)
        except OSError:
            pass

    def last(self, transcript_path) -> str | None:
        if not isinstance(transcript_path, str) or not transcript_path:
            return None
        first = transcript_path not in self._offsets
        offset = self._offsets.get(transcript_path, 0)
        try:
            if first:
                offset = max(0, os.path.getsize(transcript_path) - self.tail)
            with open(transcript_path, "rb") as f:
                f.seek(offset)
                data = f.read()
        except OSError:
            return self._last.get(transcript_path)
        start = 0
        if first and offset > 0:
            start = data.find(b"\n") + 1  # pula a linha cortada no começo da janela
        end = data.rfind(b"\n")
        if end >= start:
            for raw in data[start: end + 1].splitlines():
                if b'"tool_use"' not in raw:
                    continue
                try:
                    content = json.loads(raw)["message"]["content"]
                except (ValueError, KeyError, TypeError):
                    continue
                for c in content if isinstance(content, list) else []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        self._last[transcript_path] = describe_tool(str(c.get("name", "?")), c.get("input"))
            self._offsets[transcript_path] = offset + end + 1
        elif first:
            self._offsets[transcript_path] = offset + start
        return self._last.get(transcript_path)
