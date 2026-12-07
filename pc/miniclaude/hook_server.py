"""Servidor HTTP local que recebe os eventos dos ganchos (hook.py)."""
from __future__ import annotations

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

HOST = "127.0.0.1"
PORT = 47777


class _ExclusiveServer(ThreadingHTTPServer):
    # No Windows, SO_REUSEADDR deixa outro processo usar a mesma porta: aí dois daemons
    # brigariam pelo aparelho. Bind exclusivo garante "já está rodando".
    # No Linux é o contrário: SO_REUSEADDR só reaproveita a porta em TIME_WAIT (reabrir logo
    # depois de fechar) e nunca deixa dois processos escutando nela.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def start_hook_server(on_event: Callable[[dict], None], port: int = PORT,
                      on_permission: Callable[[dict], str | None] | None = None
                      ) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path not in ("/event", "/permission"):
                self.send_response(404)
                self.end_headers()
                return
            # Só JSON: um site aberto no navegador não consegue mandar isso sem preflight.
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                self.send_response(415)
                self.end_headers()
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                event = json.loads(self.rfile.read(n))
                if not isinstance(event, dict):
                    raise ValueError
            except ValueError:
                self.send_response(400)
                self.end_headers()
                return
            if self.path == "/permission":
                # espera o botão do aparelho; o evento também conta como os outros
                on_event(event)
                answer = on_permission(event) if on_permission else None
                body = json.dumps({"decision": answer}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            on_event(event)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    srv = _ExclusiveServer((HOST, port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
