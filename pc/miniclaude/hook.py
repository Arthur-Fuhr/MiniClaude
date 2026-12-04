"""Gancho do Claude Code: repassa o evento pro daemon e sai.

Regra de ouro: nunca atrapalhar o Claude. Timeout curto, nada no stdout,
sai SEMPRE com código 0.
"""
import sys


def main() -> None:
    try:
        import urllib.request

        port = 47777
        if "--port" in sys.argv:
            port = int(sys.argv[sys.argv.index("--port") + 1])
        body = sys.stdin.buffer.read()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/event", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        # Sem proxy (o urllib consultaria o proxy do Windows, lento e pode desviar o localhost).
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        opener.open(req, timeout=0.15).close()
    except BaseException:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
