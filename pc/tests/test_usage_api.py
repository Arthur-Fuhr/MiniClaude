import io
import json
import urllib.error
from datetime import datetime, timezone

from miniclaude import usage_api
from miniclaude.usage_api import Limits, fetch_limits, parse_usage, read_oauth_token

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def test_parse_usage():
    p = {"five_hour": {"utilization": 78.4, "resets_at": "2026-12-04T13:42:00Z"},
         "seven_day": {"utilization": 31.0, "resets_at": "2026-12-08T00:00:00Z"}}
    assert parse_usage(p, NOW) == Limits(h5=78, wk=31, reset_5h_s=6120)


def test_parse_usage_missing_fields():
    assert parse_usage({}, NOW) == Limits(None, None, None)
    assert parse_usage({"five_hour": None, "seven_day": {"utilization": None}}, NOW) == Limits(None, None, None)


def test_parse_usage_reset_in_past_is_zero():
    p = {"five_hour": {"utilization": 5, "resets_at": "2026-12-04T11:00:00+00:00"}}
    assert parse_usage(p, NOW).reset_5h_s == 0


def test_read_oauth_token_missing_file(tmp_path):
    assert read_oauth_token(tmp_path) is None


def test_read_oauth_token_without_claude_key(tmp_path):
    (tmp_path / ".credentials.json").write_text(json.dumps({"mcpOAuth": {}}))
    assert read_oauth_token(tmp_path) is None


def test_read_oauth_token_present(tmp_path):
    (tmp_path / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"accessToken": "abc"}}))
    assert read_oauth_token(tmp_path) == "abc"


def test_fetch_limits_returns_none_on_http_error(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO(b""))
    monkeypatch.setattr(usage_api.urllib.request, "urlopen", boom)
    assert fetch_limits("t") is None


def test_fetch_limits_sends_auth_headers(monkeypatch):
    seen = {}

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def fake(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        seen["beta"] = req.get_header("Anthropic-beta")
        return Resp(json.dumps({"five_hour": {"utilization": 1}}).encode())
    monkeypatch.setattr(usage_api.urllib.request, "urlopen", fake)
    assert fetch_limits("tok").h5 == 1
    assert seen == {"auth": "Bearer tok", "beta": "oauth-2025-04-20"}
