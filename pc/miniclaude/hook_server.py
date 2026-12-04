"""Servidor HTTP local que recebe os eventos dos ganchos (hook.py)."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

HOST = "127.0.0.1"
PORT = 47777


def start_hook_server(on_event: Callable[[dict], None], port: int = PORT) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/event":
                self.send_response(404)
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
            on_event(event)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer((HOST, port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
