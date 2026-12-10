"""
agents/profiler.py
------------------
Agent 1, Sensor Profiler: looks at every data stream before anyone decides anything.

Tools it runs (all in engine/):
- count_operating_states  how many operating conditions the stream has
- periodicity_score       does the signal repeat itself (0..1)

Output per stream (dict): name, kind, sampling, units, rows, window (samples per series
or per window), states found, how states were found, periodicity (median), and for the
turbofan streams a check that k-Means and the altitude rule give the same states.

Writes 01_sensor_profiler.md.
"""

import numpy as np
import pandas as pd

from agents.llm import Review
from config import BEARING_FS, INFORMATIVE_SENSORS, OP_COLUMNS
from engine.loaders import load_bearing_windows, load_cmapss
from engine.profiling import count_operating_states, periodicity_score
from engine.states import fit_states

ROLE = "Sensor Profiler"
GOAL = "Describe each sensor stream accurately before any method is chosen."
BACKSTORY = ("Reliability engineer who never trusts a dataset until its sampling, operating "
             "states and signal shape have been measured.")


def profile_turbofan(fd: str) -> dict:
    train = load_cmapss(fd, "train")
    k = count_operating_states(train[OP_COLUMNS])
    # periodicity: median over 30 engines x the 14 informative sensors
    engines = train["unit_number"].unique()[:30]
    scores = [periodicity_score(g[s].to_numpy())
              for _, g in train[train.unit_number.isin(engines)].groupby("unit_number")
              for s in INFORMATIVE_SENSORS]
    lengths = train.groupby("unit_number").size()
    match = 1.0
    if k > 1:   # do k-Means states equal the KNIME rule state = round(altitude)?
        found = fit_states(train[OP_COLUMNS], k).assign(train[OP_COLUMNS])
        table = pd.crosstab(found, train["op_setting_1"].round())
        match = float(table.max(axis=1).sum() / len(train))
    return {
        "name": f"turbofan_{fd}", "kind": "turbofan", "dataset": fd,
        "sampling": "1 reading per flight cycle", "units": int(train.unit_number.nunique()),
        "rows": int(len(train)), "window": int(lengths.median()),
        "states": k, "state_source": "k-Means on 3 operating settings, k chosen by silhouette",
        "state_rule_match": match,
        "periodicity": float(np.median(scores)), "periodicity_max": float(np.max(scores)),
    }


def profile_bearings() -> dict:
    X, meta = load_bearing_windows()
    sample = X[:: max(1, len(X) // 60)]
    scores = [periodicity_score(w[:2048]) for w in sample]
    return {
        "name": "bearing_CWRU", "kind": "bearing", "dataset": "CWRU 48 kHz drive end",
        "sampling": f"{BEARING_FS:,} samples per second", "units": int(meta.file.nunique()),
        "rows": int(len(X)), "window": int(X.shape[1]),
        "states": int(meta["load"].nunique()), "state_source": "motor load recorded with each file (0-3 hp)",
        "state_rule_match": 1.0,
        "periodicity": float(np.median(scores)), "periodicity_max": float(np.max(scores)),
    }


def markdown(profiles: list, review: Review) -> str:
    rows = "\n".join(
        f"| {p['name']} | {p['sampling']} | {p['units']} | {p['rows']:,} | {p['window']:,} | "
        f"{p['states']} | {p['periodicity']:.2f} (max {p['periodicity_max']:.2f}) |" for p in profiles)
    checks = "\n".join(
        f"- **{p['name']}**: {p['states']} operating state(s), found by {p['state_source']}."
        + (f" k-Means states agree with the KNIME rule `state = round(op_setting_1)` on "
           f"{p['state_rule_match']:.1%} of rows." if p["kind"] == "turbofan" and p["states"] > 1 else "")
        for p in profiles)
    return f"""
## What was measured

| Stream | Sampling | Units | Rows / windows | Samples per series | Operating states | Periodicity (median) |
|---|---|---|---|---|---|---|
{rows}

Periodicity = best autocorrelation after removing the trend (0 = never repeats, 1 = repeats perfectly).

## Operating states

{checks}

Different operating states are different kinds of normal, not faults. Every later step
compares a reading only with healthy readings from the same state.

## Reviewer ({review.source})

{review.explanation}
"""


def evidence_text(profiles: list) -> str:
    lines = [f"{p['name']}: sampling {p['sampling']}, {p['units']} units, {p['states']} operating states, "
             f"periodicity median {p['periodicity']:.2f}, max {p['periodicity_max']:.2f}" for p in profiles]
    return "Stream profiles measured by the tools:\n" + "\n".join(lines)
