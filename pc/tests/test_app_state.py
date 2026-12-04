from miniclaude.app_state import apply_answer, should_ask

BASE = {"port": "", "account_connected": False, "account_asked": False}


def test_should_ask_only_when_connected_and_not_asked():
    assert should_ask(BASE, connected=True) is True
    assert should_ask(BASE, connected=False) is False
    assert should_ask({**BASE, "account_asked": True}, connected=True) is False


def test_apply_answer_connect():
    out = apply_answer(dict(BASE), connect=True)
    assert out["account_asked"] is True and out["account_connected"] is True


def test_apply_answer_not_now_stops_asking():
    out = apply_answer(dict(BASE), connect=False)
    assert out["account_connected"] is False
    assert should_ask(out, connected=True) is False
