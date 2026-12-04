"""Tela Ritmo: velocidade de uso do limite de 5h e previsão de quando bate 100%."""
from __future__ import annotations

from datetime import datetime, tzinfo

from .usage_api import Limits

WINDOW_S = 30 * 60
MIN_SPAN_S = 5 * 60
WARN_S = 30 * 60
DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]


class PaceTracker:
    def __init__(self, tz: tzinfo | None = None):
        self.tz = tz
        self._samples: list[tuple[float, float]] = []
        self._reset_at: float | None = None

    def add(self, now: float, limits: Limits | None) -> None:
        if not limits or limits.h5_precise is None:
            return
        old, new = self._reset_at, limits.reset_5h_at
        if (old is None) != (new is None) or (old is not None and abs(new - old) > 60):  # nova janela de 5h
            self._samples = []
            self._reset_at = limits.reset_5h_at
        self._samples.append((now, limits.h5_precise))
        self._samples = [s for s in self._samples if now - s[0] <= WINDOW_S]

    def _rate(self, now: float) -> float | None:
        s = [x for x in self._samples if now - x[0] <= WINDOW_S]
        if len(s) < 2 or s[-1][0] - s[0][0] < MIN_SPAN_S:
            return None
        return (s[-1][1] - s[0][1]) / (s[-1][0] - s[0][0]) * 3600

    def _clock(self, ts: float) -> datetime:
        return datetime.fromtimestamp(ts, self.tz) if self.tz else datetime.fromtimestamp(ts).astimezone()

    def _hit(self, now: float, limits: Limits | None) -> float | None:
        """Quando bate 100% no ritmo atual, ou None se não bate antes do reset."""
        if not limits or limits.h5 is None:
            return None
        rate = self._rate(now)
        if rate is None or rate <= 0:
            return None
        cur = limits.h5_precise if limits.h5_precise is not None else float(limits.h5)
        hit = now + (100 - cur) / rate * 3600
        limit = limits.reset_5h_at if limits.reset_5h_at is not None else now + 5 * 3600
        return hit if hit < limit else None

    def warn(self, now: float, limits: Limits | None) -> bool:
        hit = self._hit(now, limits)
        return hit is not None and hit - now <= WARN_S

    def lines(self, now: float, limits: Limits | None, no_login: bool = False) -> tuple[str, str, str]:
        if not limits or limits.h5 is None:
            return "5h: --%", "sem login do Claude" if no_login else "sem dados do Claude", "Semana --%"
        rate = self._rate(now)
        cur = limits.h5_precise if limits.h5_precise is not None else float(limits.h5)
        l1 = f"5h: {limits.h5}%" if rate is None else f"5h: {limits.h5}% ({rate:+.0f}%/h)"
        hit = self._hit(now, limits)
        if rate is None:
            l2 = "calculando..."
        elif hit is None:
            l2 = "Nao bate ate o reset"
        else:
            l2 = f"Bate 100% as {self._clock(hit):%H:%M}"
        l3 = "Semana --%" if limits.wk is None else f"Semana {limits.wk}%"
        if limits.wk is not None and limits.wk_reset_at is not None:
            d = self._clock(limits.wk_reset_at)
            l3 += f" {DIAS[d.weekday()]} {d:%H}h"
        return l1, l2, l3
