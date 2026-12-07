import json
from datetime import datetime, timezone

import pytest

from miniclaude.plugins import teams as tm
from miniclaude.plugins.discord import TokenStore

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
WALL = NOW.timestamp()


def ev(subject, start, end, **kw):
    return {"subject": subject, "start": {"dateTime": start}, "end": {"dateTime": end}, **kw}


def test_presence_code():
    assert tm.presence_code("Available", "Available") == "A"
    assert tm.presence_code("Busy", "InAMeeting") == "M"
    assert tm.presence_code("Busy", "InACall") == "M"
    assert tm.presence_code("DoNotDisturb", "Presenting") == "M"
    assert tm.presence_code("DoNotDisturb", "DoNotDisturb") == "D"
    assert tm.presence_code("BeRightBack", "BeRightBack") == "W"
    assert tm.presence_code("PresenceUnknown", None) == "O"


def test_next_meeting_skips_past_cancelled_allday_and_free():
    events = [
        ev("Passou", "2026-12-07T10:00:00.0000000", "2026-12-07T11:00:00.0000000"),
        ev("Cancelada", "2026-12-07T12:10:00.0000000", "2026-12-07T13:00:00.0000000",
           isCancelled=True),
        ev("Feriado", "2026-12-07T00:00:00.0000000", "2026-12-08T00:00:00.0000000", isAllDay=True),
        ev("Livre", "2026-12-07T12:05:00.0000000", "2026-12-07T12:30:00.0000000", showAs="free"),
        ev("Depois", "2026-12-07T15:00:00.0000000", "2026-12-07T16:00:00.0000000"),
        ev("Daily", "2026-12-07T12:20:00.0000000", "2026-12-07T12:35:00.0000000"),
    ]
    m = tm.next_meeting(events, NOW)
    assert m["title"] == "Daily"
    assert m["start"] == datetime(2026, 12, 7, 12, 20, tzinfo=timezone.utc)


def test_next_meeting_ongoing_and_none():
    m = tm.next_meeting([ev("Agora", "2026-12-07T11:30:00", "2026-12-07T12:30:00")], NOW)
    assert m["title"] == "Agora"
    assert tm.next_meeting([], NOW) is None


def test_unread_chats():
    chats = [
        {"lastMessagePreview": {"createdDateTime": "2026-12-07T11:00:00Z",
                                "from": {"user": {"id": "outro"}}},
         "viewpoint": {"lastMessageReadDateTime": "2026-12-07T10:00:00Z"}},   # nova
        {"lastMessagePreview": {"createdDateTime": "2026-12-07T09:00:00Z",
                                "from": {"user": {"id": "outro"}}},
         "viewpoint": {"lastMessageReadDateTime": "2026-12-07T10:00:00Z"}},   # lida
        {"lastMessagePreview": {"createdDateTime": "2026-12-07T11:00:00Z",
                                "from": {"user": {"id": "eu"}}},
         "viewpoint": {"lastMessageReadDateTime": "2026-12-07T10:00:00Z"}},   # minha
        {"lastMessagePreview": {"createdDateTime": "2026-12-07T11:00:00Z",
                                "from": {"user": {"id": "outro"}}}},           # nunca lida
        {"lastMessagePreview": None},
    ]
    assert tm.unread_chats(chats, "eu") == 2


def test_state_message_meeting_minutes_and_ongoing():
    st = tm.TeamsState(wall=lambda: WALL)
    st.set(status="ok", presence="B", unread=3, mic=True,
           meeting={"title": "Reunião às 12h", "start": datetime(2026, 12, 7, 12, 4, 30,
                                                                  tzinfo=timezone.utc),
                    "end": datetime(2026, 12, 7, 13, 0, tzinfo=timezone.utc)})
    d = json.loads(st.message())
    assert d == {"t": "tm", "st": "ok", "pr": "B", "un": 3, "mt": "Reuniao as 12h", "mi": 5,
                 "on": 0, "mu": 1}
    st.set(meeting={"title": "x", "start": datetime(2026, 12, 7, 11, 0, tzinfo=timezone.utc),
                    "end": datetime(2026, 12, 7, 13, 0, tzinfo=timezone.utc)})
    d = json.loads(st.message())
    assert (d["mi"], d["on"]) == (0, 1)


def test_state_message_login_code_and_changed():
    st = tm.TeamsState(wall=lambda: WALL)
    st.set(status="login", code="ABCD1234")
    assert json.loads(st.message()) == {"t": "tm", "st": "login", "cd": "ABCD1234"}
    assert st.take_changed() is True
    assert st.take_changed() is False


# ---------- login ----------

class FakeHttp:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, url, form=None, token=None, headers=None):
        self.calls.append((url, form, token, headers))
        return self.replies.pop(0)


def make_auth(tmp_path, replies, cid="abc", wall=lambda: WALL):
    http = FakeHttp(replies)
    auth = tm.GraphAuth(lambda: cid, lambda: "organizations",
                        TokenStore(tmp_path / "t.json"), http=http, wall=wall)
    return auth, http


def test_device_login_flow(tmp_path):
    auth, http = make_auth(tmp_path, [
        {"device_code": "dev", "user_code": "XYZ", "interval": 5, "expires_in": 900},
        {"error": "authorization_pending"},
        {"error": "slow_down"},
        {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600},
    ])
    assert auth.access_token() is None
    flow = auth.start_device_login()
    assert flow["user_code"] == "XYZ"
    assert "organizations/oauth2/v2.0/devicecode" in http.calls[0][0]
    assert auth.poll_device_login(flow) is None
    assert auth.poll_device_login(flow) is None
    assert flow["interval"] == 10
    assert auth.poll_device_login(flow) == "AT"
    assert auth.access_token() == "AT"


def test_needs_admin(tmp_path):
    auth, _ = make_auth(tmp_path, [
        {"device_code": "dev", "user_code": "XYZ"},
        {"error": "invalid_grant", "error_description": "AADSTS65001: The user or administrator "
                                                        "has not consented"},
    ])
    flow = auth.start_device_login()
    with pytest.raises(tm.NeedsAdmin):
        auth.poll_device_login(flow)


def test_refresh_when_expired(tmp_path):
    t = [WALL]
    auth, http = make_auth(tmp_path, [{"access_token": "NEW", "refresh_token": "RT2",
                                       "expires_in": 3600}], wall=lambda: t[0])
    auth.store.save({"access_token": "OLD", "refresh_token": "RT", "expires_at": WALL + 10})
    assert auth.access_token() == "OLD"
    t[0] = WALL + 20
    assert auth.access_token() == "NEW"
    assert http.calls[0][1]["grant_type"] == "refresh_token"


# ---------- cliente ----------

class FakeMic:
    def __init__(self):
        self.m = False

    def muted(self):
        return self.m

    def toggle(self):
        self.m = not self.m


def test_client_reads_graph_and_mutes(tmp_path):
    def http(url, form=None, token=None, headers=None):
        assert token == "AT"
        if url.endswith("/me/presence"):
            return {"availability": "Busy", "activity": "InACall"}
        if "/me?$select=id" in url:
            return {"id": "eu"}
        if "/me/chats" in url:
            return {"value": [{"lastMessagePreview": {"createdDateTime": "2026-12-07T11:00:00Z",
                                                      "from": {"user": {"id": "x"}}}}]}
        if "/me/calendarView" in url:
            assert headers == {"Prefer": 'outlook.timezone="UTC"'}
            return {"value": [ev("Daily", "2026-12-07T12:10:00", "2026-12-07T12:20:00")]}
        raise AssertionError(url)

    store = TokenStore(tmp_path / "t.json")
    store.save({"access_token": "AT", "refresh_token": "RT", "expires_at": WALL + 999})
    auth = tm.GraphAuth(lambda: "abc", lambda: "", store, wall=lambda: WALL)
    st = tm.TeamsState(wall=lambda: WALL)
    mic = FakeMic()
    c = tm.TeamsClient(st, auth, mic=mic, http=http, clock=lambda: 0.0, wall=lambda: WALL)
    c.step()
    d = json.loads(st.message())
    assert d == {"t": "tm", "st": "ok", "pr": "M", "un": 1, "mt": "Daily", "mi": 10, "on": 0,
                 "mu": 0}
    c.command("mute")
    c.step()
    assert mic.m is True
    assert json.loads(st.message())["mu"] == 1


def test_client_without_client_id_asks_to_configure(tmp_path):
    auth = tm.GraphAuth(lambda: "", lambda: "", TokenStore(tmp_path / "t.json"))
    st = tm.TeamsState()
    tm.TeamsClient(st, auth, clock=lambda: 0.0).step()
    assert st.status == "cfg"


def test_client_401_clears_token(tmp_path):
    store = TokenStore(tmp_path / "t.json")
    store.save({"access_token": "AT", "refresh_token": "RT", "expires_at": WALL + 999})
    auth = tm.GraphAuth(lambda: "abc", lambda: "", store, wall=lambda: WALL)
    st = tm.TeamsState()
    c = tm.TeamsClient(st, auth, http=lambda *a, **k: {"_status": 401}, clock=lambda: 0.0,
                       wall=lambda: WALL)
    c.step()
    assert st.status == "err"
    assert store.load() is None


def test_pactl_mic_parses_output():
    class R:
        def __init__(self, out):
            self.stdout = out

    calls = []
    mic = tm.PactlMic(run=lambda args, **k: calls.append(args) or R("Mute: yes\n"),
                      which=lambda n: "/usr/bin/pactl")
    assert mic.muted() is True
    mic.toggle()
    assert calls[-1] == ["/usr/bin/pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"]
    assert tm.PactlMic(which=lambda n: None).muted() is None
