import json
from datetime import date

from miniclaude.daemon import Daemon
from miniclaude.usage_api import Limits


class FakeLink:
    def __init__(self):
        self.sent = []
        self.incoming = []
        self.just = True
        self.ok = True

    def send(self, data):
        if self.ok:
            self.sent.append(json.loads(data))
        return self.ok

    def read_lines(self):
        out, self.incoming = self.incoming, []
        return out

    def take_just_connected(self):
        j, self.just = self.just, False
        return j


class FakeTally:
    def scan(self): pass
    def tokens_on(self, day): return 1234


def make(limits=Limits(78, 31, 6120), token="tok"):
    calls = []

    def fetch(t):
        calls.append(t)
        return limits
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: token, fetch=fetch,
               today=lambda: date(2026, 12, 4))
    return d, calls


def types(link):
    return [m["t"] for m in link.sent]


def test_first_tick_sends_usage_and_time():
    d, calls = make()
    d.tick(now=0)
    assert calls == ["tok"]
    u = next(m for m in d.link.sent if m["t"] == "usage")
    assert u == {"t": "usage", "h5": 78, "wk": 31, "tok": 1234, "rst": 6120}
    assert "time" in types(d.link)


def test_limits_fetched_every_60s_only():
    d, calls = make()
    d.tick(now=0); d.tick(now=5); d.tick(now=59)
    assert len(calls) == 1
    d.tick(now=60)
    assert len(calls) == 2


def test_heartbeat_every_5s():
    d, _ = make()
    d.tick(now=0); d.link.sent.clear()
    d.tick(now=2)
    assert "usage" not in types(d.link)
    d.tick(now=5)
    assert "usage" in types(d.link)


def test_no_token_means_null_percent():
    d, calls = make(token=None)
    d.tick(now=0)
    assert calls == []
    u = next(m for m in d.link.sent if m["t"] == "usage")
    assert u["h5"] is None and u["wk"] is None and u["rst"] is None


def test_hook_event_forwarded_and_state_replayed_on_reconnect():
    d, _ = make()
    d.tick(now=0)
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "s1234567x", "cwd": "/a/proj"})
    d.tick(now=1)
    assert "alert" in types(d.link)
    d.link.sent.clear()
    d.link.just = True  # cabo desplugado e plugado de novo
    d.tick(now=2)
    assert {"usage", "time", "alert", "now"} <= set(types(d.link))


def test_hello_from_device_replays_state():
    d, _ = make()
    d.tick(now=0)
    d.link.sent.clear()
    d.link.incoming = [b'{"t":"hello","fw":"0.1"}']
    d.tick(now=1)
    assert "usage" in types(d.link)


def test_ack_and_clear_remove_pending_alert():
    d, _ = make()
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "s1234567x", "cwd": "/a/p"})
    d.on_hook_event({"hook_event_name": "UserPromptSubmit", "session_id": "s1234567x", "cwd": "/a/p"})
    d.tick(now=0)
    d.link.sent.clear(); d.link.just = True
    d.tick(now=1)
    assert "alert" not in types(d.link)


def test_device_ack_drops_oldest_pending_alert():
    d, _ = make()
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "aaaaaaaa1", "cwd": "/a/p"})
    d.tick(now=0)
    d.link.incoming = [b'{"t":"ack"}']
    d.tick(now=1)
    d.link.sent.clear(); d.link.just = True
    d.tick(now=2)
    assert "alert" not in types(d.link)
