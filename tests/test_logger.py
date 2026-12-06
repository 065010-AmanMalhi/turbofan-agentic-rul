from pathlib import Path
from agents.logger import RunLogger


def test_logger_creates_timestamped_md_and_appends(tmp_path: Path):
    logger = RunLogger(base_dir=tmp_path, run_timestamp="20261207_010000")
    p1 = logger.log("analyzer", "FD001_unit_1", "Jev Interpretation", "Normal operation.")
    p2 = logger.log("analyzer", "FD001_unit_2", "Jev Interpretation", "Degraded HPC.")
    assert p1 == tmp_path / "20261207_010000" / "analyzer.md"
    assert p1 == p2
    text = p1.read_text(encoding="utf-8")
    assert "FD001_unit_1" in text and "FD001_unit_2" in text
