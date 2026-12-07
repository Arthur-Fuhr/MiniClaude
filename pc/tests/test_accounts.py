import json
from pathlib import Path

from miniclaude import account
from miniclaude.account import Profile


def write_login(d: Path, email=None, config_file=None):
    d.mkdir(parents=True, exist_ok=True)
    (d / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"refreshToken": "r"}}))
    if email:
        (config_file or d / ".claude.json").write_text(
            json.dumps({"oauthAccount": {"emailAddress": email}}))


def test_default_profile_is_home_claude(tmp_path):
    ps = account.profiles(home=tmp_path, base=tmp_path / "contas", environ={})
    assert ps == [Profile("1", tmp_path / ".claude", tmp_path / ".claude.json")]


def test_default_profile_follows_claude_config_dir(tmp_path):
    cfg = tmp_path / "outro"
    ps = account.profiles(home=tmp_path, base=tmp_path / "contas",
                          environ={"CLAUDE_CONFIG_DIR": str(cfg)})
    assert ps[0] == Profile("1", cfg, cfg / ".claude.json")


def test_extra_profiles_are_numbered_folders_in_order(tmp_path):
    base = tmp_path / "contas"
    for name in ("10", "2", "lixo", "1", "0"):
        (base / name).mkdir(parents=True)
    (base / "3").write_text("arquivo, não pasta")
    ps = account.profiles(home=tmp_path, base=base, environ={})
    assert [p.id for p in ps] == ["1", "2", "10"]
    assert ps[1] == Profile("2", base / "2", base / "2" / ".claude.json")


def test_new_profile_takes_next_number(tmp_path):
    base = tmp_path / "contas"
    p = account.new_profile(base)
    assert p.id == "2" and p.claude_dir.is_dir()
    (base / "7").mkdir()
    assert account.new_profile(base).id == "8"


def test_find_profile_falls_back_to_first(tmp_path):
    ps = [Profile("1", tmp_path / "a", tmp_path / "a.json"), Profile("2", tmp_path / "b", tmp_path / "b.json")]
    assert account.find_profile(ps, "2").id == "2"
    assert account.find_profile(ps, "9").id == "1"
    assert account.find_profile(ps, "").id == "1"


def test_email_and_label(tmp_path):
    p = Profile("2", tmp_path / "c2", tmp_path / "c2" / ".claude.json")
    assert account.email(p) is None
    assert account.label(p) == "Conta 2 (sem login)"
    write_login(p.claude_dir, "eu@exemplo.com")
    assert account.email(p) == "eu@exemplo.com"
    assert account.label(p) == "Conta 2 — eu@exemplo.com"


def test_label_logged_in_without_email(tmp_path):
    p = Profile("1", tmp_path / ".claude", tmp_path / ".claude.json")
    write_login(p.claude_dir)
    assert account.label(p) == "Conta 1"


def test_email_with_broken_config(tmp_path):
    p = Profile("1", tmp_path / ".claude", tmp_path / ".claude.json")
    write_login(p.claude_dir)
    p.config_file.write_text("{ quebrado")
    assert account.email(p) is None
    p.config_file.write_text(json.dumps({"oauthAccount": "x"}))
    assert account.email(p) is None


def test_start_login_for_extra_profile_sets_config_dir(tmp_path):
    calls = []
    p = Profile("2", tmp_path / "c2", tmp_path / "c2" / ".claude.json")
    ok = account.start_login(p, which=lambda n: "C:/npm/claude.cmd",
                             popen=lambda args, **k: calls.append((args, k)), environ={"PATH": "x"})
    assert ok is True
    args, kw = calls[0]
    assert args[-3:] == ["C:/npm/claude.cmd", "auth", "login"]
    assert kw["env"]["CLAUDE_CONFIG_DIR"] == str(p.claude_dir)
    assert kw["env"]["PATH"] == "x"


def test_start_login_for_default_profile_keeps_environment(tmp_path):
    calls = []
    p = Profile("1", tmp_path / ".claude", tmp_path / ".claude.json")
    account.start_login(p, which=lambda n: "claude", popen=lambda args, **k: calls.append(k),
                        environ={"PATH": "x"})
    assert "CLAUDE_CONFIG_DIR" not in calls[0]["env"]


def test_short_name_for_device(tmp_path):
    p = Profile("2", tmp_path / "c2", tmp_path / "c2" / ".claude.json")
    assert account.short_name(p) == "Conta 2"                  # sem login
    write_login(p.claude_dir, email="arthur.fuhr.muito.longo@gmail.com")
    assert account.short_name(p) == "arthur.fuhr."             # parte antes do @, 12 letras
    q = Profile("3", tmp_path / "c3", tmp_path / "c3" / ".claude.json")
    write_login(q.claude_dir, email="ana@x.com")
    assert account.short_name(q) == "ana"
