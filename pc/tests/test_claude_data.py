import json
from datetime import date
from zoneinfo import ZoneInfo

from miniclaude.claude_data import TokenTally

SP = ZoneInfo("America/Sao_Paulo")
DAY = date(2026, 12, 4)


def line(mid="msg_1", rid="req_1", ts="2026-12-04T15:00:00Z", typ="assistant",
         usage=None):
    usage = usage or {"input_tokens": 10, "output_tokens": 5,
                      "cache_creation_input_tokens": 100, "cache_read_input_tokens": 9999}
    return json.dumps({"type": typ, "timestamp": ts, "requestId": rid,
                       "message": {"id": mid, "usage": usage}}) + "\n"


def make(tmp_path, text, name="proj/s.jsonl"):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_counts_input_output_cache_creation_not_cache_read(tmp_path):
    make(tmp_path, line())
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 115


def test_duplicate_message_and_request_counted_once(tmp_path):
    make(tmp_path, line() * 3)
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    t.scan()
    assert t.tokens_on(DAY) == 115


def test_different_messages_are_summed(tmp_path):
    make(tmp_path, line() + line(mid="msg_2", rid="req_2"))
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 230


def test_partial_last_line_read_on_next_scan(tmp_path):
    full = line()
    p = make(tmp_path, full[:40])
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 0
    p.write_text(full, encoding="utf-8")
    t.scan()
    assert t.tokens_on(DAY) == 115


def test_new_lines_appended_are_read_incrementally(tmp_path):
    p = make(tmp_path, line())
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    with p.open("a", encoding="utf-8") as f:
        f.write(line(mid="msg_2", rid="req_2"))
    t.scan()
    assert t.tokens_on(DAY) == 230


def test_day_uses_local_timezone(tmp_path):
    make(tmp_path, line(ts="2026-12-05T01:30:00Z"))
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 115
    assert t.tokens_on(date(2026, 12, 5)) == 0


def test_subagent_transcripts_included(tmp_path):
    make(tmp_path, line(), name="proj/sess/subagents/agent-1.jsonl")
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 115


def test_ignores_non_assistant_and_malformed_lines(tmp_path):
    make(tmp_path, line(typ="user") + "{not json\n" + '{"type":"assistant"}\n' + line())
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 115


def test_missing_dir_is_fine(tmp_path):
    t = TokenTally(tmp_path / "nope", tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 0


def test_old_files_are_skipped(tmp_path):
    import os, time
    p = make(tmp_path, line())
    old = time.time() - 9 * 86400
    os.utime(p, (old, old))
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.tokens_on(DAY) == 0


def test_last_write_by_session(tmp_path):
    p = make(tmp_path, line(), name="proj/abc-123.jsonl")
    t = TokenTally(tmp_path, tz=SP)
    t.scan()
    assert t.last_write("abc-123") == p.stat().st_mtime
    assert t.last_write("nope") is None


def test_scan_survives_folder_vanishing(tmp_path, monkeypatch):
    from pathlib import Path
    make(tmp_path, line())

    def boom(self, pattern):
        yield from ()
        raise FileNotFoundError("sumiu")
    monkeypatch.setattr(Path, "rglob", boom)
    t = TokenTally(tmp_path, tz=SP)
    t.scan()  # não pode levantar
