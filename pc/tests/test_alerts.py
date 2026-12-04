from miniclaude.alerts import handle_hook_event
from miniclaude.protocol import alert_msg, clear_msg, now_msg

SID = "abcdef1234567890"
CWD = r"C:\Users\x\Documents\GitHub\MiniClaude"


def ev(name, **kw):
    return {"hook_event_name": name, "session_id": SID, "cwd": CWD, **kw}


def test_user_prompt_submit_clears_and_marks_working():
    assert handle_hook_event(ev("UserPromptSubmit")) == [clear_msg(SID), now_msg("working")]


def test_stop_alerts_done():
    assert handle_hook_event(ev("Stop")) == [alert_msg("done", "MiniClaude", SID), now_msg("idle")]


def test_permission_notification_alerts_waiting():
    e = ev("Notification", notification_type="permission_prompt", message="Claude needs your permission")
    assert handle_hook_event(e) == [alert_msg("waiting", "MiniClaude", SID), now_msg("waiting")]


def test_notification_without_type_alerts_waiting():
    assert handle_hook_event(ev("Notification"))[0] == alert_msg("waiting", "MiniClaude", SID)


def test_idle_prompt_notification_ignored():
    assert handle_hook_event(ev("Notification", notification_type="idle_prompt")) == []


def test_subagent_stop_ignored():
    assert handle_hook_event(ev("SubagentStop")) == []


def test_unknown_event_ignored():
    assert handle_hook_event(ev("PreToolUse")) == []


def test_missing_cwd_uses_question_mark():
    e = {"hook_event_name": "Stop", "session_id": SID}
    assert handle_hook_event(e)[0] == alert_msg("done", "?", SID)


def test_missing_session_id_ignored():
    assert handle_hook_event({"hook_event_name": "Stop", "cwd": CWD}) == []


def test_posix_cwd():
    e = ev("Stop", cwd="/home/a/proj/")
    assert handle_hook_event(e)[0] == alert_msg("done", "proj", SID)


def test_auth_success_notification_ignored():
    assert handle_hook_event(ev("Notification", notification_type="auth_success")) == []


def test_elicitation_dialog_alerts_waiting():
    e = ev("Notification", notification_type="elicitation_dialog")
    assert handle_hook_event(e)[0] == alert_msg("waiting", "MiniClaude", SID)


# ---- nome da sessão no lugar do projeto ----
import json as _json

from miniclaude.alerts import display_text, session_title


def _transcript(tmp_path, *titles):
    p = tmp_path / "s.jsonl"
    lines = [_json.dumps({"type": "user", "message": {"content": "oi"}})]
    lines += [_json.dumps({"type": "custom-title", "customTitle": t, "sessionId": "x"}) for t in titles]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_session_title_uses_last_custom_title(tmp_path):
    p = _transcript(tmp_path, "Velho", "Firmware ESP32 com LCD e botão")
    assert session_title(str(p)) == "Firmware ESP32 com LCD e botão"


def test_session_title_missing(tmp_path):
    assert session_title(str(_transcript(tmp_path))) is None
    assert session_title(str(tmp_path / "nao-existe.jsonl")) is None
    assert session_title(None) is None


def test_display_text_strips_accents():
    assert display_text("Teste do MiniClaude (só diga oi)") == "Teste do MiniClaude (so diga oi)"
    assert display_text("Ação ç ã é") == "Acao c a e"


def test_stop_uses_session_title(tmp_path):
    p = _transcript(tmp_path, "Animação do bonequinho")
    out = handle_hook_event(ev("Stop", transcript_path=str(p)))
    assert _json.loads(out[0])["proj"] == "Animacao do bonequinho"


def test_stop_without_title_uses_folder(tmp_path):
    p = _transcript(tmp_path)
    assert _json.loads(handle_hook_event(ev("Stop", transcript_path=str(p)))[0])["proj"] == "MiniClaude"


# ---- revisão final da Fase 2 ----
def test_user_prompt_submit_does_not_read_transcript(tmp_path, monkeypatch):
    import builtins
    p = _transcript(tmp_path, "X")
    real_open = builtins.open
    opened = []
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(str(f)), real_open(f, *a, **k))[1])
    handle_hook_event(ev("UserPromptSubmit", transcript_path=str(p)))
    assert str(p) not in opened


def test_title_cache_reads_only_new_bytes(tmp_path):
    from miniclaude.alerts import TitleCache
    p = _transcript(tmp_path, "Primeiro")
    c = TitleCache()
    assert c.get(str(p)) == "Primeiro"
    # reescreve o começo (mesmo tamanho) com outro título: quem relê do início pegaria esse
    data = p.read_bytes()
    p.write_bytes(data.replace(b"Primeiro", b"Errado!!"))
    with p.open("ab") as f:
        f.write((_json.dumps({"type": "custom-title", "customTitle": "Novo"}) + "\n").encode())
    assert c.get(str(p)) == "Novo"
    p.write_bytes(p.read_bytes())  # sem nada novo: continua o último título visto
    assert c.get(str(p)) == "Novo"


def test_title_with_no_ascii_falls_back_to_folder(tmp_path):
    p = _transcript(tmp_path, "🚀🚀")
    assert _json.loads(handle_hook_event(ev("Stop", transcript_path=str(p)))[0])["proj"] == "MiniClaude"
