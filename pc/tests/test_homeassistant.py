import json
import urllib.error

from miniclaude.plugins import homeassistant as ha

STATES = [
    {"entity_id": "sensor.sala_temp", "state": "23.456",
     "attributes": {"friendly_name": "Temperatura Sala", "device_class": "temperature",
                    "unit_of_measurement": "°C"}},
    {"entity_id": "sensor.cpu", "state": "12", "attributes": {"friendly_name": "CPU"}},
    {"entity_id": "scene.trabalhar", "state": "unknown", "attributes": {"friendly_name": "Trabalhar"}},
    {"entity_id": "light.escritorio", "state": "on",
     "attributes": {"friendly_name": "Luz do Escritório Grande"}},
    {"entity_id": "switch.cafeteira", "state": "off", "attributes": {"friendly_name": "Cafeteira"}},
    {"entity_id": "light.quebrada", "state": "unavailable", "attributes": {}},
    {"entity_id": "automation.x", "state": "on", "attributes": {}},
]


def test_pick_entities_auto_order_and_format():
    items = ha.pick_entities(STATES)
    assert [(i["id"], i["name"], i["kind"], i["state"]) for i in items] == [
        ("light.escritorio", "Luz do Escrito", "L", "on"),
        ("switch.cafeteira", "Cafeteira", "S", "off"),
        ("scene.trabalhar", "Trabalhar", "C", ""),
        ("sensor.sala_temp", "Temperatura Sa", "T", "23.5C"),
    ]


def test_pick_entities_chosen_list_keeps_order():
    items = ha.pick_entities(STATES, ["switch.cafeteira", "nao.existe", "light.escritorio"])
    assert [i["id"] for i in items] == ["switch.cafeteira", "light.escritorio"]


def test_service_for():
    assert ha.service_for("light.x") == ("light", "toggle")
    assert ha.service_for("scene.x") == ("scene", "turn_on")
    assert ha.service_for("sensor.x") is None


class FakeClient:
    calls = []

    def __init__(self, url, token):
        self.url, self.token = url, token

    def states(self):
        return STATES

    def call(self, domain, service, data):
        FakeClient.calls.append((domain, service, data))


def test_plugin_states_commands_and_claude_light():
    FakeClient.calls = []
    cfg = {"ha_url": "http://ha:8123", "ha_token": "t" * 30, "ha_claude_light": "light.escritorio"}
    p = ha.HAPlugin(cfg, start_thread=False, client_factory=FakeClient, clock=lambda: 0.0)
    p.step()
    m = json.loads(p.state.message())
    assert m["st"] == "ok" and m["it"][0] == ["Luz do Escrito", "L", "on"]
    p.command(1)                       # cafeteira: toggle
    p.command(3)                       # sensor: nada
    p.on_hook_event({"hook_event_name": "Stop"})
    p.on_hook_event({"hook_event_name": "SessionEnd"})  # sem cor
    p.step()
    assert FakeClient.calls == [
        ("switch", "toggle", {"entity_id": "switch.cafeteira"}),
        ("light", "turn_on", {"entity_id": "light.escritorio", "rgb_color": [0, 200, 60],
                              "brightness_pct": 70})]


def test_plugin_without_config_and_with_bad_token():
    p = ha.HAPlugin({}, start_thread=False, client_factory=FakeClient)
    p.step()
    assert json.loads(p.state.message()) == {"t": "ha", "st": "cfg"}

    class Refuses(FakeClient):
        def states(self):
            raise urllib.error.HTTPError("u", 401, "no", {}, None)

    p = ha.HAPlugin({"ha_url": "http://x", "ha_token": "t" * 30}, start_thread=False,
                    client_factory=Refuses)
    p.step()
    assert p.state.status == "auth"
