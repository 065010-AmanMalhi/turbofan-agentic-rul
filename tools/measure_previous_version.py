"""
tools/measure_previous_version.py
---------------------------------
Measures the team's FIRST pipeline (commit 057ecea, before the redesign) on the same NASA
data, so the "before" numbers in the report can be reproduced instead of trusted.

How: checks out commit 057ecea into a temporary folder (git worktree, this checkout is not
touched), imports its own modules, and runs its offline mode (the rule-based stand-in it
used in place of the LLM) on every engine. Nothing of the old code is changed.

Writes results/previous_version.md and results/previous_version.json.
Usage:  python tools/measure_previous_version.py
"""

import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config import RESULTS_DIR, RUL_CAP  # noqa: E402
from engine.loaders import load_cmapss, load_rul_truth  # noqa: E402

OLD = "057ecea"


def main() -> dict:
    tmp = Path(tempfile.mkdtemp()) / "previous"
    subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(tmp), OLD],
                   check=True, capture_output=True)
    try:
        # the old modules import crewai at the top; its classes are not used in offline mode
        stub = types.ModuleType("crewai")
        for name in ("Agent", "LLM", "Task", "Crew", "Process"):
            setattr(stub, name, object)
        sys.modules["crewai"] = stub
        for mod in [m for m in sys.modules if m.split(".")[0] in ("engine", "agents", "jev", "run_pipeline", "config")]:
            del sys.modules[mod]                       # make sure the OLD modules are imported
        sys.path.insert(0, str(tmp))
        import run_pipeline as old                       # noqa: E402
        from agents.action_agent import decide_action    # noqa: E402
        from agents.modeler_agent import estimate_rul_cycles  # noqa: E402
        from engine.fft import compute_fft_features      # noqa: E402
        from engine.zscore import compute_zscore_features  # noqa: E402

        def judge(df):
            z = compute_zscore_features(df, old.SENSOR_COLUMNS)
            top = str(df[old.SENSOR_COLUMNS].var().idxmax())
            f = compute_fft_features(df[top].to_numpy(float))
            feats = {"cycles": len(df), "op_setting_std": float(df[old.OP_COLUMNS].std().max()),
                     "max_abs_z": z.max_abs_z, "dominant_frequency": f.dominant_frequency}
            j = old._mock_jev_decision(feats)
            return j.predicted_state, estimate_rul_cycles(feats, j), feats, len(df)

        out = {}
        for fd in ("FD001", "FD002"):
            test, truth = load_cmapss(fd, "test"), load_rul_truth(fd)
            rows = [judge(g.reset_index(drop=True)) for _, g in test.groupby("unit_number")]
            pred = np.array([r[1] for r in rows])
            train = load_cmapss(fd, "train")
            first40 = [judge(g.head(40).reset_index(drop=True))[0] for _, g in train.groupby("unit_number")]
            lowest_bin = sum(abs(r[2]["dominant_frequency"] - 1 / r[3]) < 1e-9 for r in rows)
            op_std = [float(g[old.OP_COLUMNS].std().max()) for _, g in train.groupby("unit_number")]
            out[fd] = {
                "test_engines": len(rows),
                "rmse_raw": float(np.sqrt(np.mean((pred - truth) ** 2))),
                "rmse_capped": float(np.sqrt(np.mean((pred - np.minimum(truth, RUL_CAP)) ** 2))),
                "test_engines_labelled_degraded": int(sum(r[0] == "degraded" for r in rows)),
                "train_engines_first_40_cycles_labelled_degraded": int(sum(s == "degraded" for s in first40)),
                "train_engines": len(first40),
                "fft_dominant_frequency_is_lowest_bin": int(lowest_bin),
                "train_engines_condition_shift_under_prompt_rule": int(sum(s >= 0.5 for s in op_std)),
            }
    finally:
        sys.path.remove(str(tmp))
        subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(tmp)], capture_output=True)

    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "previous_version.json").write_text(json.dumps(out, indent=2))
    rows = "\n".join(
        f"| {fd} | {v['test_engines']} | {v['rmse_raw']:.1f} | {v['rmse_capped']:.1f} | "
        f"{v['test_engines_labelled_degraded']}/{v['test_engines']} | "
        f"{v['train_engines_first_40_cycles_labelled_degraded']}/{v['train_engines']} | "
        f"{v['fft_dominant_frequency_is_lowest_bin']}/{v['test_engines']} | "
        f"{v['train_engines_condition_shift_under_prompt_rule']}/{v['train_engines']} |" for fd, v in out.items())
    md = f"""# Previous version (commit {OLD}), measured by tools/measure_previous_version.py

Offline mode of the first pipeline (its rule-based stand-in for the LLM), every engine.

| Dataset | Test engines | RUL RMSE (uncapped truth) | RUL RMSE (capped truth) | Test engines labelled degraded | Train engines' first 40 cycles labelled degraded | FFT "dominant frequency" = lowest bin | Train engines its prompt rule calls "condition_shift" |
|---|---|---|---|---|---|---|---|
{rows}
"""
    (RESULTS_DIR / "previous_version.md").write_text(md)
    print(md)
    return out


if __name__ == "__main__":
    main()
