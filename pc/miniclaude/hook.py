"""Gancho do Claude Code: repassa o evento pro daemon e sai.

Regra de ouro: nunca atrapalhar o Claude. Timeout curto, nada no stdout,
sai SEMPRE com código 0. Exceção: no PermissionRequest espera a resposta do botão do
aparelho (o daemon devolve em até 25 s) e, se houver, escreve a decisão no stdout.
"""
import sys

PERMISSION_WAIT_S = 28


def _post(port: int, path: str, body: bytes, timeout: float):
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    # Sem proxy (o urllib consultaria o proxy do Windows, lento e pode desviar o localhost).
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(req, timeout=timeout)


def decision_output(answer) -> str:
    """JSON que o Claude Code lê no stdout do gancho PermissionRequest ("" = não decide)."""
    import json
    if answer == "allow":
        decision = {"behavior": "allow"}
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
            name = json.loads(body).get("hook_event_name")
        except (ValueError, AttributeError):
            name = None
        if name == "PermissionRequest":
            with _post(port, "/permission", body, PERMISSION_WAIT_S) as r:
                out = decision_output(json.loads(r.read() or b"{}").get("decision"))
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
