from pathlib import Path
from unittest.mock import patch
from agents.logger import RunLogger
from agents.crew import run_thread_crew
from jev.jev_client import JevDecision


def test_crew_logs_all_three_agents_and_handles_n8n_down(tmp_path: Path):
    logger = RunLogger(base_dir=tmp_path, run_timestamp="20261207_020000")
    jev = JevDecision(
        predicted_state="degraded",
        confidence=0.85,
        probabilities={"normal": 0.1, "degraded": 0.85, "condition_shift": 0.05},
        model="qwen2.5:3b",
    )
    with patch("agents.crew.Crew.kickoff", return_value="Mocked crew output"), \
         patch("agents.action_agent.requests.post", side_effect=ConnectionError("n8n down")):
        res = run_thread_crew("FD001_unit_1", {"cycles": 150, "max_abs_z": 3.5}, jev, logger)
    assert res.action in ("log_only", "flag_review", "trigger_alert")
    assert res.webhook_status is None
    for name in ("analyzer.md", "modeler.md", "action.md"):
        assert (tmp_path / "20261207_020000" / name).exists()
