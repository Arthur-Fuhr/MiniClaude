import json

from miniclaude.plugins import weather as wx

FORECAST = {
    "current": {"time": "2026-12-07T15:00", "temperature_2m": 26.1,
                "apparent_temperature": 27.6, "weather_code": 61, "is_day": 1},
    "hourly": {"time": [f"2026-12-07T{h:02d}:00" for h in range(24)],
               "temperature_2m": [float(h) for h in range(24)],
               "weather_code": [0] * 24},
    "daily": {"temperature_2m_max": [29.4], "temperature_2m_min": [17.2],
              "precipitation_probability_max": [80]},
}


def test_icon_for():
    assert [wx.icon_for(c) for c in (0, 2, 3, 45, 53, 63, 81, 73, 95, None)] == \
        list("CPNFRRRSTN")


def test_parse_location_ipinfo_and_ipwho():
    assert wx.parse_location({"city": "Novo Hamburgo", "loc": "-29.67,-51.13"}) == \
        {"city": "Novo Hamburgo", "lat": -29.67, "lon": -51.13}
    assert wx.parse_location({"success": True, "city": "São Paulo", "latitude": -23.5,
                              "longitude": -46.6})["city"] == "Sao Paulo"
    assert wx.parse_location({"success": False}) is None
    assert wx.parse_location({"error": True}) is None


def test_forecast_fields():
    f = wx.forecast_fields(FORECAST, "Novo Hamburgo")
    assert f == {"c": "Novo Hamburgo", "tp": 26, "fl": 28, "ic": "R", "dy": 1, "hi": 29,
                 "lo": 17, "pp": 80, "h": [[17, 17, "C"], [19, 19, "C"], [21, 21, "C"],
                                           [23, 23, "C"]]}


def test_client_locates_with_fallback_and_sends():
    calls = []

    def get(url):
        calls.append(url)
        if "ipinfo" in url:
            raise OSError("fora do ar")
        if "ipwho" in url:
            return {"success": True, "city": "Canoas", "latitude": -29.9, "longitude": -51.2}
        return FORECAST

    st = wx.WeatherState()
    c = wx.WeatherClient(st, get_json=get, clock=lambda: 0.0)
    c.step()
    m = json.loads(st.message())
    assert m["t"] == "wx" and m["c"] == "Canoas" and m["tp"] == 26
    assert "latitude=-29.900" in calls[-1]
    assert st.take_changed() is True and st.take_changed() is False
    c.step()  # antes de 10 min não busca de novo
    assert len(calls) == 3
