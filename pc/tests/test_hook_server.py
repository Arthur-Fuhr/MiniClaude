import json
import urllib.error
import urllib.request

import pytest

from miniclaude.config import load_config, save_config
from miniclaude.hook_server import start_hook_server


def post(port, body: bytes, path="/event"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2) as r:
        return r.status


@pytest.fixture
def server():
    got = []
    srv = start_hook_server(got.append, port=0)
    yield srv.server_address[1], got
    srv.shutdown()


def test_hook_server_calls_callback(server):
    port, got = server
    assert post(port, json.dumps({"hook_event_name": "Stop"}).encode()) == 204
    assert got == [{"hook_event_name": "Stop"}]


def test_hook_server_rejects_bad_json(server):
    port, got = server
    with pytest.raises(urllib.error.HTTPError) as e:
        post(port, b"nope")
    assert e.value.code == 400
    assert got == []


def test_hook_server_404_other_path(server):
    port, _ = server
    with pytest.raises(urllib.error.HTTPError) as e:
        post(port, b"{}", path="/x")
    assert e.value.code == 404


def test_config_defaults_and_roundtrip(tmp_path):
    p = tmp_path / "config.toml"
    assert load_config(p) == {"port": "", "account_connected": False}
    save_config(p, {"port": "COM7", "account_connected": True})
    assert load_config(p) == {"port": "COM7", "account_connected": True}


def test_second_server_on_same_port_fails(server):
    port, _ = server
    with pytest.raises(OSError):
        start_hook_server(lambda e: None, port=port)


def test_requires_json_content_type(server):
    port, got = server
    req = urllib.request.Request(f"http://127.0.0.1:{port}/event", data=b"{}", method="POST",
                                 headers={"Content-Type": "text/plain"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=2)
    assert e.value.code == 415
    assert got == []
