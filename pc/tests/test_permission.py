import json
import threading
import time
import urllib.request

from miniclaude import hook, install_hooks
from miniclaude.hook_server import start_hook_server
from miniclaude.permission import PermissionBroker, summary


def test_summary_per_tool():
    assert summary({"tool_name": "Bash", "tool_input": {"command": "rm -rf  node_modules"}}) == \
        ("Bash", "rm -rf node_modules")
    assert summary({"tool_name": "Edit", "tool_input": {"file_path": "/a/b/ção.py"}}) == \
        ("Edit", "cao.py")
    assert summary({"tool_name": "mcp__github__create_issue",
                    "tool_input": {"title": "x"}}) == ("create_issue", "title=x")
    tool, text = summary({"tool_name": "Bash", "tool_input": {"command": "x" * 200}})
    assert len(text) == 100 and text.endswith("...")


def test_question_per_tool():
    from miniclaude.permission import question
    assert question("Bash") == "Rodar este comando?"
    assert question("WebFetch") == "Abrir este site?"
    assert question("mcp__github__create_issue") == "Usar create_issue?"
    assert len(question("mcp__x__" + "a" * 50)) <= 21


def answer_later(broker, answer, delay=0.05):
    def run():
        time.sleep(delay)
        msgs = broker.take_messages()
        pid = json.loads(msgs[0])["id"]
        broker.on_device({"t": "perm", "id": pid, "a": answer})
    threading.Thread(target=run, daemon=True).start()


def test_broker_allow_and_message():
    b = PermissionBroker(wait_s=2)
    answer_later(b, "allow")
    assert b.ask({"tool_name": "Bash", "tool_input": {"command": "ls"}}) == "allow"
    assert b.take_messages() == []


def test_broker_pc_choice_and_timeout_clears_screen():
    b = PermissionBroker(wait_s=2)
    answer_later(b, "pc")
    assert b.ask({"tool_name": "Bash"}) is None
    b2 = PermissionBroker(wait_s=0.05)
    assert b2.ask({"tool_name": "Bash"}) is None
    msgs = [json.loads(m) for m in b2.take_messages()]
    assert msgs[0]["tool"] == "Bash" and msgs[0]["s"] == 0
    assert msgs[0]["q"] == "Rodar este comando?"
    assert msgs[1] == {"t": "perm", "id": msgs[0]["id"], "end": 1}


def test_broker_without_device_does_not_wait():
    b = PermissionBroker(connected=lambda: False, wait_s=5)
    t = time.monotonic()
    assert b.ask({"tool_name": "Bash"}) is None
    assert time.monotonic() - t < 0.5
    assert b.take_messages() == []


def test_decision_output():
    assert hook.decision_output(None) == ""
    out = json.loads(hook.decision_output("allow"))
    assert out["hookSpecificOutput"] == {"hookEventName": "PermissionRequest",
                                         "decision": {"behavior": "allow"}}
    assert json.loads(hook.decision_output("deny"))["hookSpecificOutput"]["decision"][
        "behavior"] == "deny"


def test_hook_server_permission_endpoint():
    seen = []
    srv = start_hook_server(seen.append, port=0, on_permission=lambda ev: "deny")
    try:
        port = srv.server_address[1]
        req = urllib.request.Request(f"http://127.0.0.1:{port}/permission",
                                     data=json.dumps({"hook_event_name": "PermissionRequest"}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=2) as r:
            assert json.loads(r.read()) == {"decision": "deny"}
        assert seen[0]["hook_event_name"] == "PermissionRequest"
    finally:
        srv.shutdown()
        srv.server_close()


def test_install_hooks_permission_timeout():
    s = install_hooks.merge_hooks({}, "cmd")
    assert s["hooks"]["PermissionRequest"][0]["hooks"][0]["timeout"] == 30
    assert s["hooks"]["Stop"][0]["hooks"][0]["timeout"] == 5
