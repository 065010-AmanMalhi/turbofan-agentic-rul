"""
engine/loaders.py
-----------------
Reads the two datasets into clean pandas / numpy objects. No analysis happens here.

Functions
- load_cmapss(fd, split)   -> DataFrame with the 26 named C-MAPSS columns
                              fd = "FD001".."FD004", split = "train" or "test"
- load_rul_truth(fd)       -> numpy array: NASA's true remaining life of each test engine
- load_bearing_windows()   -> (X, meta): X is (n_windows, 4096) vibration samples,
                              meta says file, label, load, rpm, window index and role
"""

from pathlib import Path

import numpy as np
import pandas as pd

from config import BEARING_FILE, CMAPSS_COLUMNS, RAW_DIR


def _require(path: Path) -> Path:
    """Fail with a message that tells the user exactly how to fix it."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing. Run `python download_data.py` (turbofan files) or "
            f"`python tools/prepare_bearing_data.py` (bearing file) first."
        )
    return path


def load_cmapss(fd: str, split: str) -> pd.DataFrame:
    """Read train_FDxxx.txt or test_FDxxx.txt (space separated, no header)."""
    path = _require(RAW_DIR / f"{split}_{fd}.txt")
    # sep=r"\s+" handles the single spaces and the trailing space on every line
    return pd.read_csv(path, sep=r"\s+", header=None, names=CMAPSS_COLUMNS)


def load_rul_truth(fd: str) -> np.ndarray:
    """NASA's answer key: true remaining cycles for each test engine, in engine order."""
    path = _require(RAW_DIR / f"RUL_{fd}.txt")
    return pd.read_csv(path, header=None)[0].to_numpy()


def load_bearing_windows() -> tuple[np.ndarray, pd.DataFrame]:
    """Load the prepared CWRU windows and their description table."""
    data = np.load(_require(BEARING_FILE), allow_pickle=False)
    meta = pd.DataFrame(data["meta"], columns=["file", "label", "load", "rpm", "window", "role"])
    meta[["load", "rpm", "window"]] = meta[["load", "rpm", "window"]].astype(int)
    return data["X"].astype(np.float64), meta
