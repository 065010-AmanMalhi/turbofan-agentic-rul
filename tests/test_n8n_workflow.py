import json
from pathlib import Path


def test_n8n_workflow_json_structure():
    data = json.loads(Path("automation/n8n_workflow.json").read_text(encoding="utf-8"))
    node_types = [n["type"] for n in data["nodes"]]
    assert "n8n-nodes-base.webhook" in node_types
    assert "n8n-nodes-base.switch" in node_types
