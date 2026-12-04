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
