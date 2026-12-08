"""Shared test helpers: a stand-in /v1/systemone server and a writable crewAI folder."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

_local = Path(__file__).resolve().parent.parent / ".pytest_cache" / "crewai_appdata"
_local.mkdir(parents=True, exist_ok=True)
os.environ["LOCALAPPDATA"] = str(_local)
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")


class StubSystemOne:
    """Answers like Ollama's /v1/systemone. `reply(question_name, question)` decides each answer."""

    def __init__(self, reply):
        self.reply, self.requests = reply, []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                stub.requests.append(body)
                answers = {n: stub.reply(n, q) for n, q in body["questions"].items()}
                data = json.dumps({"model": body["model"], "answers": answers,
                                   "usage": {"input_tokens": 1, "output_tokens": 0}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def systemone():
    servers = []

    def make(reply):
        s = StubSystemOne(reply)
        servers.append(s)
        return s
    yield make
    for s in servers:
        s.server.shutdown()
