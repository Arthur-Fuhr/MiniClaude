import json

from miniclaude.protocol import (
    alert_msg, clear_msg, now_msg, parse_device_line, time_msg, usage_msg,
)


def test_usage_msg_with_nulls():
    assert usage_msg(None, None, 1234567, None) == b'{"t":"usage","h5":null,"wk":null,"tok":1234567,"rst":null}\n'


def test_usage_msg_values():
    assert json.loads(usage_msg(78, 31, 5, 6120)) == {"t": "usage", "h5": 78, "wk": 31, "tok": 5, "rst": 6120}


def test_alert_msg_truncates_project():
    m = json.loads(alert_msg("done", "UmProjetoComNomeMuitoLongoMesmo!", "abcdef12"))
    assert m == {"t": "alert", "kind": "done", "proj": "UmProjetoComNomeMuitoLon", "sid": "abcdef12"}


def test_alert_msg_truncates_sid_to_8():
    assert json.loads(alert_msg("waiting", "p", "abcdef1234567"))["sid"] == "abcdef12"


def test_clear_now_time_msgs():
    assert clear_msg("abcdef1234") == b'{"t":"clear","sid":"abcdef12"}\n'
    assert now_msg("working") == b'{"t":"now","state":"working"}\n'
    assert time_msg(100, -10800) == b'{"t":"time","epoch":100,"tz":-10800}\n'


def test_non_ascii_project_is_utf8():
    assert "ção".encode() in alert_msg("done", "Ação", "x")


def test_parse_device_line():
    assert parse_device_line(b'{"t":"ack"}\r\n') == {"t": "ack"}
    assert parse_device_line(b"garbage boot log\n") is None
    assert parse_device_line(b'{"x":1}\n') is None
    assert parse_device_line(b"\xff\xfe\n") is None


def test_new_screen_messages():
    from miniclaude.protocol import now_msg, pace_msg, sessions_msg
    assert json.loads(sessions_msg([{"n": "A", "s": "w", "ago": 3}])) == {"t": "sessions", "items": [{"n": "A", "s": "w", "ago": 3}]}
    assert json.loads(now_msg("working", n="Sessao", act="Lendo x", since=5)) == {
        "t": "now", "state": "working", "n": "Sessao", "act": "Lendo x", "since": 5}
    assert json.loads(pace_msg("a", "b", "c")) == {"t": "pace", "l1": "a", "l2": "b", "l3": "c"}


def test_usage_no_login_flag_and_pace_warn():
    from miniclaude.protocol import pace_msg
    assert json.loads(usage_msg(None, None, 5, None, nl=True))["nl"] is True
    assert "nl" not in json.loads(usage_msg(1, 2, 3, 4))
    assert json.loads(pace_msg("a", "b", "c", warn=True))["warn"] is True
    assert "warn" not in json.loads(pace_msg("a", "b", "c"))


def test_accounts_and_renew_msgs():
    from miniclaude.protocol import accounts_msg, renew_msg
    assert json.loads(accounts_msg([("1", "ana")], "1")) == {
        "t": "accts", "items": [{"id": "1", "n": "ana"}], "a": "1"}
    assert json.loads(renew_msg("5h")) == {"t": "renew", "w": "5h"}
