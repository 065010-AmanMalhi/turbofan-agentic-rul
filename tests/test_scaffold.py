from pathlib import Path


def test_raw_dataset_present():
    raw = Path("data/raw")
    for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt", "train_FD002.txt"):
        assert (raw / name).exists(), f"Missing {name}"
