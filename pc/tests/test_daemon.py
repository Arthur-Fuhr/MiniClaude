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
        self.connected = True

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


def test_limits_fetched_every_5min_only():
    d, calls = make()
    d.tick(now=0); d.tick(now=5); d.tick(now=299)
    assert len(calls) == 1
    d.tick(now=300)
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


# ---- correções da revisão final ----
class ExplodingTally(FakeTally):
    def scan(self):
        raise FileNotFoundError("pasta sumiu no meio do scan")


def test_safe_tick_survives_exceptions():
    d = Daemon(link=FakeLink(), tally=ExplodingTally(), token_getter=lambda: None,
               fetch=lambda t: None, today=lambda: date(2026, 12, 4))
    d.safe_tick(now=0)  # não pode levantar
    d.safe_tick(now=10)


class ActivityTally(FakeTally):
    def __init__(self):
        self.writes = {}

    def last_write(self, session_id):
        return self.writes.get(session_id)


def test_waiting_alert_cleared_when_session_writes_again():
    clock = [1000.0]
    tally = ActivityTally()
    d = Daemon(link=FakeLink(), tally=tally, token_getter=lambda: None, fetch=lambda t: None,
               today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    sid = "abcdef1234567890"
    tally.writes[sid] = 999.0
    d.on_hook_event({"hook_event_name": "Notification", "notification_type": "permission_prompt",
                     "session_id": sid, "cwd": "/a/p"})
    d.tick(now=0)
    # escrita logo depois do aviso (dentro da margem) não conta
    tally.writes[sid] = 1001.0
    clock[0] = 1004.0
    d.link.sent.clear()
    d.tick(now=5)
    assert "clear" not in types(d.link)
    # usuário aprovou: Claude voltou a escrever
    tally.writes[sid] = 1010.0
    clock[0] = 1011.0
    d.tick(now=10)
    assert {"t": "clear", "sid": "abcdef12"} in d.link.sent
    d.link.sent.clear(); d.link.just = True
    d.tick(now=11)
    assert "alert" not in types(d.link)


def test_done_alert_not_cleared_by_activity():
    clock = [1000.0]
    tally = ActivityTally()
    d = Daemon(link=FakeLink(), tally=tally, token_getter=lambda: None, fetch=lambda t: None,
               today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "s1", "cwd": "/a/p"})
    d.tick(now=0)
    tally.writes["s1"] = 2000.0; clock[0] = 2001.0
    d.link.sent.clear()
    d.tick(now=5)
    assert "clear" not in types(d.link)


# ---- Fase 2: status e troca de login ----
def test_status_reflects_limits_and_connection():
    d, _ = make()
    d.tick(now=0)
    assert d.status() == {"connected": True, "h5": 78, "wk": 31, "tok": 1234}
    d.link.connected = False
    assert d.status()["connected"] is False


def test_status_before_any_tick():
    d, _ = make()
    assert d.status() == {"connected": True, "h5": None, "wk": None, "tok": 1234}


def test_set_token_getter_forces_next_fetch():
    d, calls = make(token=None)
    d.tick(now=0)
    assert calls == []
    d.set_token_getter(lambda: "novo")
    d.tick(now=1)
    assert calls == ["novo"]


# ---- telas Sessões / Agora / Ritmo ----
def _transcript_with_tool(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Edit", "input": {"file_path": "/a/ui.cpp"}}]}}) + "\n", encoding="utf-8")
    return str(p)


def test_heartbeat_sends_sessions_now_and_pace(tmp_path):
    clock = [1000.0]
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: "t",
               fetch=lambda t: Limits(78, 31, 6120), today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    p = tmp_path / "s.jsonl"
    p.write_text("", encoding="utf-8")
    d.on_hook_event({"hook_event_name": "UserPromptSubmit", "session_id": "s1", "cwd": "/a/Proj",
                     "transcript_path": str(p)})
    d.tick(now=0)
    assert [m for m in d.link.sent if m["t"] == "now"][-1]["act"] == "Pensando..."
    p.write_text(open(_transcript_with_tool(tmp_path / ".."), encoding="utf-8").read(), encoding="utf-8")
    clock[0] = 1030.0
    d.link.sent.clear()
    d.tick(now=5)
    sent = {m["t"]: m for m in d.link.sent}
    assert sent["sessions"]["items"] == [{"n": "Proj", "s": "w", "ago": 30}]
    assert sent["now"] == {"t": "now", "state": "working", "n": "Proj", "act": "Editando ui.cpp", "since": 30}
    assert sent["pace"]["l1"].startswith("5h: 78%")


def test_now_says_parado_after_stop():
    clock = [0.0]
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: None, fetch=lambda t: None,
               today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "s1", "cwd": "/a/Proj"})
    d.tick(now=0)
    now = [m for m in d.link.sent if m["t"] == "now"][-1]
    assert now["act"] == "Parado" and now["state"] == "idle"


def test_now_without_sessions():
    d, _ = make()
    d.tick(now=0)
    now = [m for m in d.link.sent if m["t"] == "now"][-1]
    assert now["act"] == "Nenhuma sessao"


def test_permission_answered_sets_session_back_to_working():
    clock = [1000.0]
    tally = ActivityTally()
    d = Daemon(link=FakeLink(), tally=tally, token_getter=lambda: None, fetch=lambda t: None,
               today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    d.on_hook_event({"hook_event_name": "Notification", "notification_type": "permission_prompt",
                     "session_id": "abcdef1234", "cwd": "/a/p"})
    d.tick(now=0)
    tally.writes["abcdef1234"] = 1010.0
    clock[0] = 1011.0
    d.link.sent.clear()
    d.tick(now=10)
    sess = [m for m in d.link.sent if m["t"] == "sessions"][-1]
    assert sess["items"][0]["s"] == "w"


def test_screen_error_does_not_skip_rest_of_tick():
    d, _ = make()
    d._send_screens = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
    d.on_hook_event({"hook_event_name": "Stop", "session_id": "s1234567x", "cwd": "/a/p"})
    d.tick(now=0)
    d.link.sent.clear(); d.link.just = True
    d.tick(now=1)
    assert "alert" in types(d.link)


# ---- 429: menos consultas, guardar o último valor bom ----
def test_failed_fetch_keeps_last_good_limits_and_backs_off():
    results = [Limits(40, 20, 3600), None, None, Limits(45, 21, 3000)]
    calls = []

    def fetch(t):
        calls.append(t)
        return results[len(calls) - 1]
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: "t", fetch=fetch,
               today=lambda: date(2026, 12, 4))
    d.tick(now=0)
    d.tick(now=300)                       # falhou: continua mostrando 40%
    u = [m for m in d.link.sent if m["t"] == "usage"][-1]
    assert u["h5"] == 40
    d.tick(now=600); assert len(calls) == 2   # espera 10 min depois da 1a falha
    d.tick(now=900); assert len(calls) == 3   # falhou de novo: espera 20 min
    d.tick(now=2000); assert len(calls) == 3
    d.tick(now=2100); assert len(calls) == 4
    assert [m for m in d.link.sent if m["t"] == "usage"][-1]["h5"] == 45


def test_last_good_limits_expire_after_30min():
    results = [Limits(40, 20, 3600)] + [None] * 10
    calls = []
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: "t",
               fetch=lambda t: (calls.append(t), results[len(calls) - 1])[1], today=lambda: date(2026, 12, 4))
    for now in range(0, 1900, 5):
        d.tick(now=now)
    assert [m for m in d.link.sent if m["t"] == "usage"][-1]["h5"] is None
    pace = [m for m in d.link.sent if m["t"] == "pace"][-1]
    assert pace["l2"] == "sem dados do Claude"


def test_no_login_message_only_without_token():
    d, _ = make(token=None)
    d.tick(now=0)
    assert [m for m in d.link.sent if m["t"] == "pace"][-1]["l2"] == "sem login do Claude"


def test_usage_carries_no_login_flag():
    d, _ = make(token=None)
    d.tick(now=0)
    assert [m for m in d.link.sent if m["t"] == "usage"][-1]["nl"] is True


# ---- revisão das animações / 429 ----
def test_limits_error_does_not_block_heartbeat():
    calls = []

    def boom():
        calls.append(1)
        raise OSError("arquivo de login travado")
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=boom, fetch=lambda t: None,
               today=lambda: date(2026, 12, 4))
    d.safe_tick(now=0)
    d.safe_tick(now=0.2)
    d.safe_tick(now=5)
    assert len(calls) == 1                         # não tenta de novo a cada ciclo
    assert "usage" in types(d.link)                # o heartbeat continua saindo


def test_kept_limits_dropped_after_5h_window_resets():
    clock = [1000.0]
    lim = Limits(95, 30, 60, reset_5h_at=1060.0)
    results = [lim, None, None]
    d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: "t",
               fetch=lambda t: results.pop(0) if results else None,
               today=lambda: date(2026, 12, 4), wall=lambda: clock[0])
    d.tick(now=0)
    clock[0] = 1100.0                               # passou do reset: 95% não vale mais
    d.tick(now=300)
    assert [m for m in d.link.sent if m["t"] == "usage"][-1]["h5"] is None


def test_switch_account_drops_old_limits_and_fetches_new():
    d, calls = make()
    d.tick(now=0)
    assert d.status()["h5"] == 78
    d.link.sent.clear()
    d.switch_account(lambda: "tok2")
    assert d.status()["h5"] is None  # nunca mostra o número da conta antiga
    d.fetch = lambda t: calls.append(t) or Limits(5, 6, 100)
    d.tick(now=1)  # não espera os 5 min
    assert calls[-1] == "tok2"
    assert d.status()["h5"] == 5


def test_switch_account_during_fetch_discards_old_result():
    d, calls = make()

    def fetch(t):
        d.switch_account(lambda: None)  # trocou de conta enquanto consultava
        return Limits(99, 99, 1)
    d.fetch = fetch
    d.tick(now=0)
    assert d.status()["h5"] is None


def test_switch_account_resets_backoff():
    d, calls = make(limits=None)
    d.tick(now=0)
    d.tick(now=601)
    assert d._fails == 2
    d.switch_account(lambda: "tok2")
    assert d._fails == 0 and d._next_limits is None


# ---------- bip quando o limite renova ----------
def renew_daemon(lim, clock):
    results = [lim]
    return Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: "t",
                  fetch=lambda t: results.pop(0) if results else None,
                  today=lambda: date(2026, 12, 4), wall=lambda: clock[0])


def renews(link):
    return [m["w"] for m in link.sent if m["t"] == "renew"]


def test_renew_5h_sent_once_when_window_ends():
    clock = [1000.0]
    d = renew_daemon(Limits(95, 30, 60, reset_5h_at=1060.0, wk_reset_at=99999.0), clock)
    d.tick(now=0)
    assert renews(d.link) == []
    clock[0] = 1061.0
    d.tick(now=1)
    assert renews(d.link) == ["5h"]
    clock[0] = 1070.0
    d.tick(now=6)
    assert renews(d.link) == ["5h"]                 # só uma vez


def test_renew_weekly():
    clock = [1000.0]
    d = renew_daemon(Limits(10, 95, 60, reset_5h_at=5000.0, wk_reset_at=1030.0), clock)
    d.tick(now=0)
    clock[0] = 1031.0
    d.tick(now=1)
    assert renews(d.link) == ["wk"]


def test_no_renew_beep_long_after_reset_or_without_limits():
    clock = [1000.0]
    d = renew_daemon(Limits(95, 30, 60, reset_5h_at=1060.0), clock)
    d.tick(now=0)
    clock[0] = 1060.0 + 3600                        # PC dormiu: renovou faz tempo, sem bip
    d.tick(now=1)
    assert renews(d.link) == []
    d2, _ = make(token=None)                       # sem login: nada
    d2.tick(now=0)
    assert renews(d2.link) == []


# ---------- contas no aparelho ----------
def test_accounts_sent_on_connect_and_when_changed():
    d, _ = make()
    info = [([("1", "joao"), ("2", "Conta 2")], "1")]
    d.accounts = lambda: info[0]
    d.tick(now=0)
    acc = [m for m in d.link.sent if m["t"] == "accts"]
    assert acc == [{"t": "accts", "items": [{"id": "1", "n": "joao"}, {"id": "2", "n": "Conta 2"}],
                    "a": "1"}]
    d.link.sent.clear()
    d.tick(now=5)
    assert "accts" not in types(d.link)            # nada mudou: não repete
    info[0] = ([("1", "joao"), ("2", "Conta 2")], "2")
    d.tick(now=10)
    assert [m["a"] for m in d.link.sent if m["t"] == "accts"] == ["2"]


def test_device_asks_to_switch_account():
    d, _ = make()
    asked = []
    d.accounts = lambda: ([("1", "a"), ("2", "b")], "1")
    d.on_account_request = asked.append
    d.tick(now=0)
    d.link.incoming = [b'{"t":"use_acct","id":"2"}']
    d.tick(now=1)
    assert asked == ["2"]
    d.link.incoming = [b'{"t":"use_acct","id":"9"}', b'{"t":"use_acct","id":7}']
    d.tick(now=2)
    assert asked == ["2"]                          # conta que não existe / id estranho: ignora
