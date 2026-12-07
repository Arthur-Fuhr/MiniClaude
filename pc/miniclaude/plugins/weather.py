"""Plugin Clima: tempo agora, máxima/mínima do dia e as próximas horas, pro app Clima e pra
tela de descanso do aparelho.

- Onde: a cidade aproximada pelo IP público (ipinfo.io; se falhar, ipwho.is), descoberta uma
  vez por dia. Só o IP vai pra esses serviços; nada do aparelho nem do Claude.
- Tempo: Open-Meteo (grátis, sem cadastro nem chave), a cada 10 minutos.

Pro aparelho vai a mensagem "wx": cidade, temperatura, ícone, máx/mín, chuva e 4 horas.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime

from ..protocol import weather_msg

log = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEO_URLS = ("https://ipinfo.io/json", "https://ipwho.is/")
REFRESH_S = 600        # tempo: a cada 10 min
GEO_REFRESH_S = 86400  # cidade: uma vez por dia
RETRY_S = 120
HOURS = 4              # próximas horas na tela
HOUR_STEP = 2          # de 2 em 2 horas


def icon_for(code: int | None) -> str:
    """Código WMO do Open-Meteo -> ícone do aparelho: C limpo, P poucas nuvens, N nublado,
    F neblina, R chuva, S neve, T trovoada."""
    if code is None:
        return "N"
    if code == 0:
        return "C"
    if code in (1, 2):
        return "P"
    if code == 3:
        return "N"
    if code in (45, 48):
        return "F"
    if 71 <= code <= 77 or code in (85, 86):
        return "S"
    if code >= 95:
        return "T"
    return "R"  # garoa (51-57), chuva (61-67), pancadas (80-82)


def _ascii(s: str, n: int) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(ch for ch in s if 32 <= ord(ch) < 127)[:n].strip()


def parse_location(d: dict) -> dict | None:
    """{"city", "lat", "lon"} da resposta do ipinfo ("loc": "lat,lon") ou do ipwho."""
    try:
        if "loc" in d:
            lat, lon = (float(x) for x in str(d["loc"]).split(","))
        else:
            if d.get("success") is False:
                return None
            lat, lon = float(d["latitude"]), float(d["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    return {"city": _ascii(d.get("city") or "", 18), "lat": lat, "lon": lon}


def forecast_fields(d: dict, city: str) -> dict:
    """Campos da mensagem "wx" a partir da resposta do Open-Meteo."""
    cur = d.get("current") or {}
    daily = d.get("daily") or {}
    hourly = d.get("hourly") or {}

    def first(key):
        v = daily.get(key) or []
        return v[0] if v else None

    f = {"c": city, "tp": round(cur.get("temperature_2m", 0)),
         "fl": round(cur.get("apparent_temperature", cur.get("temperature_2m", 0))),
         "ic": icon_for(cur.get("weather_code")), "dy": 1 if cur.get("is_day", 1) else 0}
    hi, lo, pp = first("temperature_2m_max"), first("temperature_2m_min"), \
        first("precipitation_probability_max")
    if hi is not None:
        f["hi"] = round(hi)
    if lo is not None:
        f["lo"] = round(lo)
    if pp is not None:
        f["pp"] = int(pp)
    # próximas horas: a partir da hora seguinte à "current"
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    codes = hourly.get("weather_code") or []
    now = str(cur.get("time", ""))[:13]  # "2026-12-07T15"
    start = next((i for i, t in enumerate(times) if t[:13] > now), None)
    hrs = []
    if start is not None:
        for i in range(start + HOUR_STEP - 1, len(times), HOUR_STEP):
            if len(hrs) == HOURS or i >= len(temps):
                break
            hrs.append([int(times[i][11:13]), round(temps[i]),
                        icon_for(codes[i] if i < len(codes) else None)])
    f["h"] = hrs
    return f


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "MiniClaude",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


class WeatherState:
    def __init__(self):
        self._lock = threading.Lock()
        self._fields: dict | None = None
        self._sent: bytes | None = None

    def set(self, fields: dict | None) -> None:
        with self._lock:
            self._fields = fields

    def message(self) -> bytes | None:
        with self._lock:
            return weather_msg(self._fields) if self._fields else None

    def take_changed(self) -> bool:
        m = self.message()
        with self._lock:
            changed = m != self._sent
            self._sent = m
        return changed


class WeatherClient:
    def __init__(self, state: WeatherState, get_json=_get_json, clock=time.monotonic):
        self.state = state
        self._get = get_json
        self.clock = clock
        self._loc: dict | None = None
        self._loc_at = 0.0
        self._next = 0.0

    def locate(self) -> dict | None:
        for url in GEO_URLS:
            try:
                loc = parse_location(self._get(url))
            except Exception:
                log.debug("clima: %s falhou", url, exc_info=True)
                continue
            if loc:
                log.info("clima: cidade %s", loc["city"] or "(sem nome)")
                return loc
        return None

    def step(self) -> None:
        now = self.clock()
        if now < self._next:
            return
        self._next = now + RETRY_S
        if self._loc is None or now - self._loc_at > GEO_REFRESH_S:
            loc = self.locate()
            if loc:
                self._loc, self._loc_at = loc, now
        if self._loc is None:
            log.warning("clima: não achei a cidade pelo IP")
            return
        q = urllib.parse.urlencode({
            "latitude": f"{self._loc['lat']:.3f}", "longitude": f"{self._loc['lon']:.3f}",
            "current": "temperature_2m,apparent_temperature,weather_code,is_day",
            "hourly": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto", "forecast_days": 2})
        try:
            self.state.set(forecast_fields(self._get(f"{FORECAST_URL}?{q}"), self._loc["city"]))
            self._next = now + REFRESH_S
        except Exception:
            log.warning("clima: Open-Meteo falhou, tento de novo em %d s", RETRY_S)

    def run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            self.step()
            stop.wait(5)


class WeatherPlugin:
    def __init__(self, cfg: dict, start_thread: bool = True):
        self.state = WeatherState()
        self.client = WeatherClient(self.state)
        self._stop = threading.Event()
        if start_thread:
            threading.Thread(target=self.client.run, args=(self._stop,), daemon=True,
                             name="weather").start()

    def stop(self) -> None:
        self._stop.set()
