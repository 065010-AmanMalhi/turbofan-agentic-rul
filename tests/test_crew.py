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


def test_crew_handles_n8n_non_2xx_status(tmp_path: Path):
    from unittest.mock import MagicMock

    logger = RunLogger(base_dir=tmp_path, run_timestamp="20261207_020001")
    jev = JevDecision(
        predicted_state="condition_shift",
        confidence=0.80,
        probabilities={"normal": 0.15, "degraded": 0.05, "condition_shift": 0.80},
        model="qwen2.5:3b",
    )
    mock_post = MagicMock()
    mock_post.status_code = 404
    mock_post.text = "Not Found"
    with patch("agents.crew.Crew.kickoff", return_value="Mocked crew output"), \
         patch("agents.action_agent.requests.post", return_value=mock_post):
        res = run_thread_crew("FD002_unit_1", {"cycles": 120, "max_abs_z": 2.1}, jev, logger)
    assert res.action == "flag_review"
    assert res.webhook_status == 404
