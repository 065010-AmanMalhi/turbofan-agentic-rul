"""n8n workflow files: structure, and the work-order JavaScript run for real in Node.js."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

AUTO = Path(__file__).resolve().parent.parent / "automation"


def load(name):
    return json.loads((AUTO / name).read_text())


def test_router_is_one_connected_chain_ending_in_a_reply():
    wf = load("n8n_action_router.json")
    names = [n["name"] for n in wf["nodes"]]
    assert names[0] == "Planner webhook" and names[-1] == "Reply to Planner"
    for a, b in zip(names, names[1:]):
        assert wf["connections"][a]["main"][0][0]["node"] == b
    hook = wf["nodes"][0]["parameters"]
    assert hook["path"] == "turbofan-action" and hook["responseMode"] == "responseNode"
    telegram = next(n for n in wf["nodes"] if n["name"] == "Telegram alert")
    assert telegram["onError"] == "continueRegularOutput"      # Telegram failing never stops the reply
    assert telegram["disabled"] is True                        # activates even before a bot exists


def test_trigger_calls_our_api_container():
    wf = load("n8n_run_trigger.json")
    http = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.httpRequest")
    assert http["parameters"]["url"] == "http://api:8765/run"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_work_order_code_runs_on_a_real_payload(tmp_path):
    code = next(n for n in load("n8n_action_router.json")["nodes"] if n["name"] == "Build work orders")
    payload = {"body": {"run_id": "2026-12-09_10-00-00", "counts": {"ground_engine": 1, "monitor": 1},
                        "work_orders": [
                            {"stream": "turbofan_FD002", "unit": "u7", "final_action": "monitor", "confidence": 0.8,
                             "probability": 0.8, "source": "decision_model", "guard": "accepted", "predicted_rul_cycles": 70, "health_index": 1.2},
                            {"stream": "turbofan_FD002", "unit": "u9", "final_action": "ground_engine", "confidence": 1.0,
                             "probability": 1.0, "source": "rule_fallback", "guard": "accepted", "predicted_rul_cycles": 5, "health_index": 4.1}]}}
    script = tmp_path / "run.js"
    script.write_text(
        "const $input = { first: () => ({ json: %s }) };\n"
        "const out = (function(){ %s })();\n"
        "console.log(JSON.stringify({ json: out[0].json, text: Buffer.from(out[0].binary.data.data, 'base64').toString() }));"
        % (json.dumps(payload), code["parameters"]["jsCode"]))
    result = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    assert result["json"]["n_orders"] == 2
    assert result["json"]["file_path"] == "/files/work_orders_2026-12-09_10-00-00.md"
    assert "Ground now (1): u9" in result["json"]["telegram_text"]
    lines = result["text"].splitlines()
    assert "| WO-2026-12-09_10-00-00-001 | turbofan_FD002 | u9 | ground_engine |" in lines[6]   # most urgent first


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_run_id_cannot_escape_the_folder(tmp_path):
    code = next(n for n in load("n8n_action_router.json")["nodes"] if n["name"] == "Build work orders")
    script = tmp_path / "run.js"
    script.write_text("const $input = { first: () => ({ json: {body: {run_id: '../../etc/x', work_orders: []}} }) };\n"
                      "const out = (function(){ %s })(); console.log(out[0].json.file_path);" % code["parameters"]["jsCode"])
    path = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout.strip()
    assert path == "/files/work_orders_______etc_x.md"
