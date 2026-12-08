"""
reference_python/turbofan_reference.py
--------------------------------------
A Python copy of the KNIME workflow `knime/turbofan_health_rul.knwf`, step for step.
It has two jobs:
1. prove the KNIME results are right (tools/compare_knime.py compares the two), and
2. let the agents run on a machine without KNIME (they then say so in their md files).

KNIME node                         ->  line(s) below
CSV Reader (train, test, rul)      ->  load_cmapss / load_rul_truth
Math Formula  state = round(op_setting_1)  ->  add_state
Row Filter  time_in_cycles <= 30   ->  healthy mask
Unpivot + GroupBy (mean, std)      ->  state_baseline
Unpivot + Joiner + Math Formula z + Pivot  ->  state_zscores
Math Formula abs + GroupBy mean    ->  health_index
GroupBy max cycle + Math Formula min(max - cycle, 125)  ->  rul_labels
Random Forest Learner (Regression) ->  RandomForestRegressor(200 trees, sqrt features, seed 42)
Random Forest Predictor            ->  model.predict on each test engine's last cycle
Numeric Scorer                     ->  metrics()
CSV Writer x 5                     ->  write_outputs

Why the state is the rounded altitude setting: the six FD002 flight conditions sit at
altitudes 0, 10, 20, 25, 35 and 42 (thousand ft), never more than 0.008 away. k-Means on
all three settings (engine/states.py) finds the same six groups row for row; KNIME uses
the rounding because one Math Formula node cannot land in a bad k-Means start.

Usage:  python reference_python/turbofan_reference.py --dataset FD002
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import (HEALTHY_CYCLES, INFORMATIVE_SENSORS, RANDOM_SEED,  # noqa: E402
                    REFERENCE_OUT_DIR, RF_TREES, RUL_CAP)
from engine.loaders import load_cmapss, load_rul_truth  # noqa: E402
from engine.zscore import health_index, state_baseline, state_zscores  # noqa: E402

FEATURES = INFORMATIVE_SENSORS + ["time_in_cycles"]   # 14 state z-scores + cycle number


def add_state(df: pd.DataFrame) -> pd.DataFrame:
    """KNIME Math Formula: state = round($op_setting_1$)."""
    out = df.copy()
    out["state"] = out["op_setting_1"].round().astype(int).abs()   # abs turns -0 into 0
    return out


def rul_labels(train: pd.DataFrame) -> pd.Series:
    """Remaining cycles until failure for every training row, capped at 125."""
    last = train.groupby("unit_number")["time_in_cycles"].transform("max")
    return (last - train["time_in_cycles"]).clip(upper=RUL_CAP)


def to_feature_table(df: pd.DataFrame, z: pd.DataFrame) -> pd.DataFrame:
    """Columns KNIME has after its Pivot: ids, state, 14 z columns, health index."""
    table = df[["unit_number", "time_in_cycles", "state"]].join(z)
    table["health_index"] = health_index(z)
    return table


def metrics(pred: np.ndarray, truth: np.ndarray) -> dict:
    """Same numbers as KNIME's Numeric Scorer, against capped and raw truth."""
    capped = np.minimum(truth, RUL_CAP)
    err = pred - capped
    ss_res, ss_tot = float((err ** 2).sum()), float(((capped - capped.mean()) ** 2).sum())
    return {
        "rmse_capped": float(np.sqrt(np.mean(err ** 2))),
        "mae_capped": float(np.mean(np.abs(err))),
        "r2_capped": 1 - ss_res / ss_tot,
        "rmse_raw": float(np.sqrt(np.mean((pred - truth) ** 2))),
        "engines": int(len(truth)),
    }


def run(dataset: str = "FD002", out_dir: Path = REFERENCE_OUT_DIR) -> dict:
    train, test = add_state(load_cmapss(dataset, "train")), add_state(load_cmapss(dataset, "test"))
    truth = load_rul_truth(dataset)

    healthy = train["time_in_cycles"] <= HEALTHY_CYCLES
    base = state_baseline(train, INFORMATIVE_SENSORS, "state", healthy)
    train_t = to_feature_table(train, state_zscores(train, base, INFORMATIVE_SENSORS, "state"))
    test_t = to_feature_table(test, state_zscores(test, base, INFORMATIVE_SENSORS, "state"))

    model = RandomForestRegressor(n_estimators=RF_TREES, max_features="sqrt",
                                  random_state=RANDOM_SEED, n_jobs=-1)
    model.fit(train_t[FEATURES], rul_labels(train))

    last = test_t.loc[test_t.groupby("unit_number")["time_in_cycles"].idxmax()].sort_values("unit_number")
    last = last.reset_index(drop=True)
    last["predicted_rul"] = model.predict(last[FEATURES])
    last["true_rul"] = truth
    last["true_rul_capped"] = np.minimum(truth, RUL_CAP)
    scores = metrics(last["predicted_rul"].to_numpy(), truth)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = dataset.lower()
    base.to_csv(out_dir / f"{name}_baseline.csv", index=False)
    cols = ["unit_number", "time_in_cycles", "state", "health_index"]
    train_t[cols].to_csv(out_dir / f"{name}_train_health.csv", index=False)
    test_t[cols].to_csv(out_dir / f"{name}_test_health.csv", index=False)
    last[cols + ["predicted_rul", "true_rul", "true_rul_capped"]].to_csv(
        out_dir / f"{name}_test_predictions.csv", index=False)
    (out_dir / f"{name}_metrics.json").write_text(json.dumps(scores, indent=2))
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--dataset", default="FD002", choices=["FD001", "FD002"])
    print(json.dumps(run(parser.parse_args().dataset), indent=2))
