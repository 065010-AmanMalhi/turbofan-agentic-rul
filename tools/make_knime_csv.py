"""
tools/make_knime_csv.py
-----------------------
Turns NASA's space-separated text files into ordinary comma CSVs with a header row,
so the KNIME CSV Reader opens them with default settings (no delimiter tricks).

Writes data/csv/train_FDxxx.csv, test_FDxxx.csv and rul_FDxxx.csv
(rul file columns: unit_number, true_rul). The values are not changed in any way.

Usage:  python tools/make_knime_csv.py            (FD001 and FD002)
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import ROOT  # noqa: E402
from engine.loaders import load_cmapss, load_rul_truth  # noqa: E402

OUT = ROOT / "data" / "csv"


def main(datasets=("FD001", "FD002")) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for fd in datasets:
        for split in ("train", "test"):
            load_cmapss(fd, split).to_csv(OUT / f"{split}_{fd}.csv", index=False)
        truth = load_rul_truth(fd)
        pd.DataFrame({"unit_number": range(1, len(truth) + 1), "true_rul": truth}).to_csv(
            OUT / f"rul_{fd}.csv", index=False)
        print(f"{fd}: written to {OUT}")


if __name__ == "__main__":
    main()
