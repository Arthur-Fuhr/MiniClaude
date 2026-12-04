import json

from miniclaude.usage_api import CLIENT_ID, TOKEN_URL, TokenStore

NOW = 1_000_000.0  # segundos
SCOPES = ["user:inference", "user:profile"]


def write_creds(tmp_path, expires_in_s, extra=None):
    d = {"mcpOAuth": {"x": {"accessToken": "mcp"}},
         "claudeAiOauth": {"accessToken": "old-acc", "refreshToken": "old-ref",
                           "expiresAt": int((NOW + expires_in_s) * 1000), "scopes": SCOPES,
                           "subscriptionType": "max"}}
    if extra:
        d.update(extra)
    p = tmp_path / ".credentials.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


class FakePost:
    def __init__(self, response=None, fail=False):
        self.calls = []
        self.response = response
        self.fail = fail

    def __call__(self, url, body):
        self.calls.append((url, body))
        if self.fail:
            raise OSError("rede caiu")
        return self.response


def store(tmp_path, post):
    return TokenStore(tmp_path, post=post, now=lambda: NOW)


def test_fresh_token_is_returned_without_refresh(tmp_path):
    write_creds(tmp_path, expires_in_s=3600)
    post = FakePost()
    assert store(tmp_path, post).get() == "old-acc"
    assert post.calls == []


def test_expiring_token_is_refreshed_and_saved(tmp_path):
    p = write_creds(tmp_path, expires_in_s=60)
    post = FakePost({"access_token": "new-acc", "refresh_token": "new-ref", "expires_in": 28800})
    assert store(tmp_path, post).get() == "new-acc"
    assert post.calls == [(TOKEN_URL, {"grant_type": "refresh_token", "refresh_token": "old-ref",
                                       "client_id": CLIENT_ID, "scope": "user:inference user:profile"})]
    saved = json.loads(p.read_text(encoding="utf-8"))
    o = saved["claudeAiOauth"]
    assert o["accessToken"] == "new-acc" and o["refreshToken"] == "new-ref"
    assert o["expiresAt"] == int((NOW + 28800) * 1000)
    assert o["subscriptionType"] == "max" and o["scopes"] == SCOPES
    assert saved["mcpOAuth"] == {"x": {"accessToken": "mcp"}}


def test_refresh_without_new_refresh_token_keeps_old(tmp_path):
    p = write_creds(tmp_path, expires_in_s=-10)
    post = FakePost({"access_token": "new-acc", "expires_in": 100})
    assert store(tmp_path, post).get() == "new-acc"
    assert json.loads(p.read_text(encoding="utf-8"))["claudeAiOauth"]["refreshToken"] == "old-ref"


def test_failed_refresh_of_expired_token_returns_none(tmp_path):
    p = write_creds(tmp_path, expires_in_s=-10)
    before = p.read_text(encoding="utf-8")
    assert store(tmp_path, FakePost(fail=True)).get() is None
    assert p.read_text(encoding="utf-8") == before


def test_failed_refresh_of_still_valid_token_returns_old(tmp_path):
    write_creds(tmp_path, expires_in_s=60)
    assert store(tmp_path, FakePost(fail=True)).get() == "old-acc"


def test_bad_refresh_response_is_a_failure(tmp_path):
    write_creds(tmp_path, expires_in_s=-10)
    assert store(tmp_path, FakePost({"error": "invalid_grant"})).get() is None


def test_failed_refresh_is_not_retried_every_call(tmp_path):
    write_creds(tmp_path, expires_in_s=-10)
    post = FakePost(fail=True)
    s = store(tmp_path, post)
    s.get(); s.get(); s.get()
    assert len(post.calls) == 1


def test_no_credentials_returns_none(tmp_path):
    assert store(tmp_path, FakePost()).get() is None
