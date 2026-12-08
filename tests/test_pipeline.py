"""End-to-end tests of run_pipeline.py (no real Ollama or n8n needed)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import run_pipeline


def receiver():
    """Stand-in n8n webhook: records what it receives, answers like the real workflow."""
    got = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"status": "accepted", "work_orders_filed": len(got[-1]["work_orders"])}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, got


@pytest.fixture(scope="module")
def offline_run(tmp_path_factory):
    return run_pipeline.run(offline=True, runs_dir=tmp_path_factory.mktemp("runs"), log=lambda *a: None)


def test_offline_run_writes_every_agent_file(offline_run):
    names = {p.name for p in offline_run.iterdir()}
    assert {"00_run_summary.md", "01_sensor_profiler.md", "02_method_selector.md",
            "03_prognostics_analyst.md", "04_maintenance_planner.md", "decisions.json"} <= names
    assert "offline" in (offline_run / "00_run_summary.md").read_text()


def test_methods_are_zscore_for_engines_and_fft_for_bearings(offline_run):
    text = (offline_run / "02_method_selector.md").read_text()
    assert "| turbofan_FD002 | **zscore**" in text and "| bearing_CWRU | **fft**" in text


def test_no_truly_critical_engine_is_left_flying(offline_run):
    scores = json.loads((offline_run / "decisions.json").read_text())["scores"]
    assert scores["critical_missed"] == 0
    assert scores["faulty_bearings_actioned"] == scores["faulty_bearings"]


def test_guard_overrides_a_reckless_decision_model(systemone, tmp_path, monkeypatch):
    # a decision model that says "log_only" with high confidence for every unit
    def reckless(name, q):
        if q["type"] == "noul":
            return {"type": "noul", "noul": 0.5}
        opts = list(q["criteria"])
        return {"type": "choice", "choice": "log_only", "confidence": 0.95,
                "probabilities": {o: (0.95 if o == "log_only" else 0.05 / (len(opts) - 1)) for o in opts}}
    srv = systemone(reckless)
    n8n, got = receiver()
    monkeypatch.setattr(run_pipeline, "OLLAMA_URL", srv.url)
    try:
        folder = run_pipeline.run(use_llm=False, runs_dir=tmp_path,
                                  n8n_url=f"http://127.0.0.1:{n8n.server_port}/webhook", log=lambda *a: None)
    finally:
        n8n.shutdown()
    data = json.loads((folder / "decisions.json").read_text())
    critical = [d for d in data["decisions"] if d.get("predicted_rul_cycles", 99) <= 15]
    assert critical and all(d["final_action"] == "ground_engine" for d in critical)
    assert all("safety override" in d["guard"] for d in critical)
    assert data["n8n"]["sent"] and got and got[0]["work_orders"]
    assert "decision_model" in (folder / "04_maintenance_planner.md").read_text()
