from miniclaude.sessions import SessionTracker


def ev(name, sid, cwd="/p/Proj", **kw):
    return {"hook_event_name": name, "session_id": sid, "cwd": cwd, **kw}


def test_states_from_events():
    t = SessionTracker()
    t.on_event(ev("UserPromptSubmit", "a"), now=100)
    assert t.items(now=110) == [{"n": "Proj", "s": "w", "ago": 10}]
    t.on_event(ev("Notification", "a", notification_type="permission_prompt"), now=120)
    assert t.items(now=120)[0]["s"] == "a"
    t.on_event(ev("Stop", "a"), now=130)
    assert t.items(now=190) == [{"n": "Proj", "s": "d", "ago": 60}]


def test_ignored_notification_keeps_state():
    t = SessionTracker()
    t.on_event(ev("UserPromptSubmit", "a"), now=100)
    t.on_event(ev("Notification", "a", notification_type="idle_prompt"), now=105)
    assert t.items(now=105)[0]["s"] == "w"


def test_order_and_limit_of_three():
    t = SessionTracker()
    for i, sid in enumerate("abcd"):
        t.on_event(ev("UserPromptSubmit", sid, cwd=f"/p/P{sid}"), now=100 + i)
    names = [x["n"] for x in t.items(now=200)]
    assert names == ["Pd", "Pc", "Pb"]


def test_done_sessions_expire_after_two_hours():
    t = SessionTracker()
    t.on_event(ev("Stop", "a"), now=0)
    t.on_event(ev("UserPromptSubmit", "b"), now=0)
    assert [x["n"] for x in t.items(now=7201)] == ["Proj"]
    assert t.items(now=7201)[0]["s"] == "w"


def test_session_end_removes():
    t = SessionTracker()
    t.on_event(ev("UserPromptSubmit", "a"), now=0)
    t.on_event(ev("SessionEnd", "a"), now=1)
    assert t.items(now=2) == []
    assert t.current(now=2) is None


def test_without_session_id_ignored():
    t = SessionTracker()
    t.on_event({"hook_event_name": "Stop"}, now=0)
    assert t.items(now=0) == []


def test_name_is_cut_to_18():
    t = SessionTracker()
    t.on_event(ev("Stop", "a", cwd="/p/UmNomeDePastaBemComprido"), now=0)
    assert t.items(now=0)[0]["n"] == "UmNomeDePastaBemCo"


def test_current_is_most_recent():
    t = SessionTracker()
    t.on_event(ev("UserPromptSubmit", "a", cwd="/p/A", transcript_path="/t/a.jsonl"), now=0)
    t.on_event(ev("Stop", "b", cwd="/p/B"), now=5)
    cur = t.current(now=10)
    assert cur["n"] == "B" and cur["s"] == "d" and cur["since"] == 5
    t.on_event(ev("UserPromptSubmit", "a", cwd="/p/A", transcript_path="/t/a.jsonl"), now=20)
    cur = t.current(now=25)
    assert cur["sid"] == "a" and cur["transcript"] == "/t/a.jsonl" and cur["s"] == "w"


# ---- revisão ----
def test_working_session_goes_idle_when_transcript_stops():
    writes = {"a": 100.0}
    t = SessionTracker(last_write=lambda sid: writes.get(sid))
    t.on_event(ev("UserPromptSubmit", "a"), now=100)
    assert t.items(now=600)[0]["s"] == "w"          # 500 s sem escrever: ainda trabalhando
    assert t.items(now=800)[0]["s"] == "i"          # > 10 min sem escrever: parado (Esc, fechou)
    writes["a"] = 790.0
    t2 = SessionTracker(last_write=lambda sid: writes.get(sid))
    t2.on_event(ev("UserPromptSubmit", "a"), now=100)
    assert t2.items(now=800)[0]["s"] == "w"         # escreveu há pouco


def test_mark_working_after_permission_answered():
    t = SessionTracker()
    t.on_event(ev("Notification", "a", notification_type="permission_prompt"), now=0)
    t.mark_working("a", now=50)
    assert t.items(now=60) == [{"n": "Proj", "s": "w", "ago": 10}]
    t.mark_working("nao-existe", now=60)


def test_session_end_hook_is_installed():
    from miniclaude.install_hooks import EVENTS
    assert "SessionEnd" in EVENTS
