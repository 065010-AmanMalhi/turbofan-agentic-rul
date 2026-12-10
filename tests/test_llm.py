"""crewAI review against a stand-in OpenAI-compatible chat server (what Ollama exposes at /v1)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from agents.llm import review


def chat_server(content):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                               "choices": [{"index": 0, "finish_reason": "stop",
                                            "message": {"role": "assistant", "content": content}}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_review_parses_flags_and_ignores_unknown_units():
    reply = 'Final Answer: {"agree": false, "flag_units": ["u3", "u999"], "explanation": "u3 looks off."}'
    srv = chat_server(reply)
    try:
        r = review("Reviewer", "check", "engineer", "evidence", ask_units=["u1", "u3"],
                   base_url=f"http://127.0.0.1:{srv.server_port}")
    finally:
        srv.shutdown()
    assert r.source == "llm", r.explanation
    assert r.agree is False and r.flag_units == ["u3"]


def test_review_unavailable_does_not_crash():
    r = review("Reviewer", "check", "engineer", "evidence", base_url="http://127.0.0.1:9", timeout=3)
    assert r.source == "unavailable" and r.agree is True
