from pathlib import Path
import pytest
from run_pipeline import load_thread_data


def test_load_thread_data_raises_on_missing_dataset(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_thread_data(
            "FD999",
            units=[1],
            all_units=False,
            processed_dir=tmp_path,
            raw_dir=tmp_path,
        )


def test_load_fd001_subset():
    threads = load_thread_data(
        "FD001",
        units=[1, 2],
        all_units=False,
        processed_dir=Path("data/processed"),
        raw_dir=Path("data/raw"),
    )
    assert "FD001_unit_1" in threads and "FD001_unit_2" in threads
    assert len(threads["FD001_unit_1"].columns) == 26
