"""Soma os tokens gastos lendo os transcripts .jsonl do Claude Code."""
from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import date, datetime, tzinfo
from pathlib import Path

MAX_AGE_S = 8 * 86400  # só precisa de hoje + histórico de 7 dias


class TokenTally:
    def __init__(self, projects_dir: Path, tz: tzinfo | None = None):
        self.projects_dir = Path(projects_dir)
        self.tz = tz
        self._offsets: dict[Path, int] = {}
        self._seen: set[tuple[str, str]] = set()
        self._per_day: dict[date, int] = defaultdict(int)
        self._mtimes: dict[str, float] = {}

    def scan(self) -> None:
        if not self.projects_dir.is_dir():
            return
        cutoff = time.time() - MAX_AGE_S
        try:
            for path in self.projects_dir.rglob("*.jsonl"):
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                if mtime < cutoff:
                    continue
                self._mtimes[path.stem] = mtime
                self._read_new(path)
        except OSError:
            # pasta apagada no meio da varredura (limpeza do Claude Code): tenta de novo no próximo ciclo
            return

    def tokens_on(self, day: date) -> int:
        return self._per_day.get(day, 0)

    def last_write(self, session_id: str) -> float | None:
        """mtime do transcript principal da sessão (<session_id>.jsonl), visto no último scan."""
        return self._mtimes.get(session_id)

    def _read_new(self, path: Path) -> None:
        offset = self._offsets.get(path, 0)
        try:
            with path.open("rb") as f:
                f.seek(offset)
                data = f.read()
        except OSError:
            return
        end = data.rfind(b"\n")
        if end < 0:
            return
        for raw in data[: end + 1].splitlines():
            self._ingest(raw)
        self._offsets[path] = offset + end + 1

    def _ingest(self, raw: bytes) -> None:
        try:
            d = json.loads(raw)
            if d.get("type") != "assistant":
                return
            msg = d["message"]
            usage = msg["usage"]
            key = (msg["id"], d.get("requestId", ""))
            ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
        except (ValueError, KeyError, TypeError, AttributeError):
            return
        if key in self._seen:
            return
        self._seen.add(key)
        total = sum(int(usage.get(k) or 0) for k in
                    ("input_tokens", "output_tokens", "cache_creation_input_tokens"))
        self._per_day[ts.astimezone(self.tz).date()] += total
