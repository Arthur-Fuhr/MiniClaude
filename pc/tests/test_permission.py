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
    assert s["hooks"]["PermissionRequest"][0]["hooks"][0]["timeout"] == 120
    assert s["hooks"]["Stop"][0]["hooks"][0]["timeout"] == 5


ASK = {"tool_name": "AskUserQuestion", "tool_input": {"questions": [
    {"question": "Qual banco de dados?", "header": "Banco", "multiSelect": False,
     "options": [{"label": "Postgres"}, {"label": "SQLite"}]},
    {"question": "Quais extras?", "header": "Extras", "multiSelect": True,
     "options": [{"label": "Cache"}, {"label": "Fila"}, {"label": "Logs"}]}]}}


def answer_each(broker, answers):
    def run():
        for a in answers:
            for _ in range(200):
                msgs = [json.loads(m) for m in broker.take_messages()]
                asks = [m for m in msgs if m.get("t") == "ask" and "q" in m]
                if asks:
                    broker.on_device({"t": "ask", "id": asks[0]["id"], "a": a})
                    break
                time.sleep(0.01)
    threading.Thread(target=run, daemon=True).start()


def test_ask_questions_one_by_one():
    b = PermissionBroker(ask_wait_s=2)
    answer_each(b, [[1], [0, 2]])
    assert b.ask(ASK) == {"answers": {"Qual banco de dados?": "SQLite",
                                      "Quais extras?": ["Cache", "Logs"]}}


def test_ask_pc_on_any_question_gives_none():
    b = PermissionBroker(ask_wait_s=2)
    answer_each(b, [[0], "pc"])
    assert b.ask(ASK) is None


def test_ask_message_shape():
    b = PermissionBroker(ask_wait_s=0.05)
    assert b.ask(ASK) is None
    m = json.loads(b.take_messages()[0])
    assert m == {"t": "ask", "id": m["id"], "i": 1, "n": 2, "q": "Qual banco de dados?",
                 "h": "Banco", "m": 0, "o": ["Postgres", "SQLite"], "s": 0}


def test_decision_output_with_answers():
    out = json.loads(hook.decision_output({"answers": {"Qual banco de dados?": "SQLite"}}, ASK))
    d = out["hookSpecificOutput"]["decision"]
    assert d["behavior"] == "allow"
    assert d["updatedInput"]["questions"] == ASK["tool_input"]["questions"]
    assert d["updatedInput"]["answers"] == {"Qual banco de dados?": "SQLite"}


def test_exit_plan_mode_summary_and_decision():
    ev = {"tool_name": "ExitPlanMode", "tool_input": {"plan": "## Plano\n- **Passo 1**: criar X"}}
    assert summary(ev) == ("ExitPlanMode", "Plano Passo 1 : criar X")
    from miniclaude.permission import question
    assert question("ExitPlanMode") == "Aprovar o plano?"
    d = json.loads(hook.decision_output("allow", ev))["hookSpecificOutput"]["decision"]
    assert d == {"behavior": "allow", "updatedInput": ev["tool_input"]}
