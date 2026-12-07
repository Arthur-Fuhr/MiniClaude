"""Gancho do Claude Code: repassa o evento pro daemon e sai.

Regra de ouro: nunca atrapalhar o Claude. Timeout curto, nada no stdout,
sai SEMPRE com código 0. Exceção: no PermissionRequest espera a resposta do botão do
aparelho (o daemon devolve em até 25 s) e, se houver, escreve a decisão no stdout.
"""
import sys

PERMISSION_WAIT_S = 115  # o daemon responde antes (permissão 25 s, cada pergunta 90 s)


def _post(port: int, path: str, body: bytes, timeout: float):
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    # Sem proxy (o urllib consultaria o proxy do Windows, lento e pode desviar o localhost).
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(req, timeout=timeout)


def decision_output(answer, event: dict | None = None) -> str:
    """JSON que o Claude Code lê no stdout do gancho PermissionRequest ("" = não decide).
    answer {"answers": {...}}: respostas do AskUserQuestion, devolvidas junto com as perguntas."""
    import json
    if isinstance(answer, dict) and isinstance(answer.get("answers"), dict):
        questions = ((event or {}).get("tool_input") or {}).get("questions", [])
        decision = {"behavior": "allow",
                    "updatedInput": {"questions": questions, "answers": answer["answers"]}}
    elif answer == "allow":
        decision = {"behavior": "allow"}
        if (event or {}).get("tool_name") == "ExitPlanMode":
            # o ExitPlanMode só aceita "allow" com o input de volta (o plano aprovado)
            decision["updatedInput"] = (event or {}).get("tool_input") or {}
    elif answer == "deny":
        decision = {"behavior": "deny", "message": "Recusado no botão do MiniClaude."}
    else:
        return ""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                              "decision": decision}})


def main() -> None:
    try:
        import json

        port = 47777
        if "--port" in sys.argv:
            port = int(sys.argv[sys.argv.index("--port") + 1])
        body = sys.stdin.buffer.read()
        try:
            event = json.loads(body)
            name = event.get("hook_event_name")
        except (ValueError, AttributeError):
            event, name = None, None
        if name == "PermissionRequest":
            with _post(port, "/permission", body, PERMISSION_WAIT_S) as r:
                out = decision_output(json.loads(r.read() or b"{}").get("decision"), event)
            if out:
                sys.stdout.write(out)
                sys.stdout.flush()
            return
        _post(port, "/event", body, 0.15).close()
    except BaseException:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
