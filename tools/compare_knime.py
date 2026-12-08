"""
tools/compare_knime.py
----------------------
Checks that the KNIME workflow produced the right numbers, by comparing its CSV
exports with the Python reference (reference_python/turbofan_reference.py).

Checks (all must pass)
1. Baseline: same (state, sensor) pairs; mean and std equal within 0.1 % (relative).
   KNIME and pandas may differ in the last digits, or in whether std divides by n or n-1;
   with about 1,300 healthy rows per state that difference is about 0.04 %.
2. Health index: same rows; largest relative difference below 0.1 %.
3. RUL: KNIME's and Python's Random Forests are different programs, so predictions are
   not identical. Required: RMSE within 2 cycles, and predictions correlated above 0.95.

Usage:  python tools/compare_knime.py --dataset FD002
Writes results/knime_parity_<dataset>.md and exits with code 1 if any check fails.
"""

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import KNIME_OUT_DIR, REFERENCE_OUT_DIR, RESULTS_DIR  # noqa: E402

KEYS = ["unit_number", "time_in_cycles"]


@dataclass
class ParityReport:
    checks: list = field(default_factory=list)     # (name, passed, detail)

    @property
    def passed(self) -> bool:
        return all(ok for _, ok, _ in self.checks)

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.checks.append((name, bool(ok), detail))

    def markdown(self, dataset: str) -> str:
        lines = [f"# KNIME vs Python parity check ({dataset})", "",
                 "| Check | Result | Detail |", "|---|---|---|"]
        lines += [f"| {n} | {'PASS' if ok else 'FAIL'} | {d} |" for n, ok, d in self.checks]
        lines += ["", f"**Overall: {'PASS' if self.passed else 'FAIL'}**", ""]
        return "\n".join(lines)


def _read(folder: Path, name: str) -> pd.DataFrame:
    path = Path(folder) / name
    if not path.exists():
        raise FileNotFoundError(f"{path} not found")
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    return df


def compare(knime_dir: Path, ref_dir: Path, dataset: str = "FD002") -> ParityReport:
    name, report = dataset.lower(), ParityReport()

    kb, rb = _read(knime_dir, f"{name}_baseline.csv"), _read(ref_dir, f"{name}_baseline.csv")
    m = kb.merge(rb, on=["state", "sensor"], suffixes=("_k", "_p"))
    rel = lambda a, b: float((np.abs(m[a] - m[b]) / np.abs(m[b]).clip(lower=1e-9)).max())
    ok = len(m) == len(rb) == len(kb) and rel("mean_k", "mean_p") < 1e-3 and rel("std_k", "std_p") < 1e-3
    report.add("Baseline per state", ok,
               f"{len(m)}/{len(rb)} rows matched; max relative diff mean {rel('mean_k', 'mean_p'):.2e}, "
               f"std {rel('std_k', 'std_p'):.2e}")

    for split in ("train", "test"):
        kh, rh = _read(knime_dir, f"{name}_{split}_health.csv"), _read(ref_dir, f"{name}_{split}_health.csv")
        h = kh.merge(rh, on=KEYS, suffixes=("_k", "_p"))
        diff = float(((h["health_index_k"] - h["health_index_p"]).abs()
                       / h["health_index_p"].abs().clip(lower=1e-6)).max()) if len(h) else np.inf
        report.add(f"Health index ({split})", len(h) == len(rh) and diff < 1e-3,
                   f"{len(h)}/{len(rh)} rows matched; max relative diff {diff:.2e}")

    kp, rp = _read(knime_dir, f"{name}_test_predictions.csv"), _read(ref_dir, f"{name}_test_predictions.csv")
    p = kp.merge(rp, on="unit_number", suffixes=("_k", "_p"))
    rmse = lambda col: float(np.sqrt(np.mean((p[col] - p["true_rul_capped_p"]) ** 2)))
    corr = float(np.corrcoef(p["predicted_rul_k"], p["predicted_rul_p"])[0, 1])
    gap = abs(rmse("predicted_rul_k") - rmse("predicted_rul_p"))
    report.add("RUL model", len(p) == len(rp) and gap < 2.0 and corr > 0.95,
               f"RMSE KNIME {rmse('predicted_rul_k'):.2f} vs Python {rmse('predicted_rul_p'):.2f} "
               f"(gap {gap:.2f}); correlation {corr:.3f}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="FD002")
    parser.add_argument("--knime-dir", default=str(KNIME_OUT_DIR))
    parser.add_argument("--ref-dir", default=str(REFERENCE_OUT_DIR))
    args = parser.parse_args()
    rep = compare(Path(args.knime_dir), Path(args.ref_dir), args.dataset)
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"knime_parity_{args.dataset.lower()}.md"
    out.write_text(rep.markdown(args.dataset))
    print(rep.markdown(args.dataset))
    sys.exit(0 if rep.passed else 1)
