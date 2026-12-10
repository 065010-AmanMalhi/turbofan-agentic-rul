"""
agents/analyst.py
-----------------
Agent 3, Prognostics Analyst: carries out the method the Selector chose.

Turbofan streams (z-score branch)
- Reads the KNIME exports in knime_outputs/, but only after the parity check
  (tools/compare_knime.py -> results/knime_parity_<fd>.md) has passed. Otherwise it runs the
  identical Python reference fresh and says so in the md.
- Per test engine: state, health index (mean |z| vs its own state's normal), trend of the
  health index over the last 10 cycles, predicted RUL; health state:
  critical (RUL <= 15) / degrading (RUL <= 80 or health index > 3) / healthy.
- Accuracy against NASA's answer key, and the "states ignored" comparison.

Bearing stream (FFT branch)
- FFT features per window, z-scores against each load state's own healthy baseline.
- Per recording: share of windows flagged; health state faulty (>= 50 %) / suspect (>= 10 %) / healthy.

Writes 03_prognostics_analyst.md and charts (PNG) into the run folder.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # draw to files, no screen needed
import matplotlib.pyplot as plt           # noqa: E402
import numpy as np                        # noqa: E402
import pandas as pd                       # noqa: E402

from agents.llm import Review             # noqa: E402
from config import (HEALTH_FLAG_Z, HEALTHY_CYCLES, INFORMATIVE_SENSORS, KNIME_OUT_DIR,  # noqa: E402
                    REFERENCE_OUT_DIR, RESULTS_DIR, RUL_CAP, RUL_GROUND, RUL_MONITOR)
from engine.bearing_analysis import analyse_bearings  # noqa: E402
from engine.loaders import load_bearing_windows, load_cmapss  # noqa: E402
from engine.zscore import health_index, state_baseline, state_zscores  # noqa: E402

ROLE = "Prognostics Analyst"
GOAL = "Turn the chosen analysis into a health state and remaining life for every unit."
BACKSTORY = ("Prognostics engineer for aircraft engines and rotating machinery; separates "
             "'different operating condition' from 'wearing out' before calling anything a fault.")

OUTPUT_FILES = ["baseline.csv", "train_health.csv", "test_health.csv", "test_predictions.csv"]


# ---------------------------------------------------------------- turbofan (z-score branch)
def load_model_outputs(fd: str) -> tuple[dict, str]:
    """Use KNIME's exports if they passed the parity check; otherwise the Python reference."""
    name = fd.lower()
    parity = RESULTS_DIR / f"knime_parity_{name}.md"
    have_knime = all((KNIME_OUT_DIR / f"{name}_{f}").exists() for f in OUTPUT_FILES)
    passed = parity.exists() and "**Overall: PASS**" in parity.read_text(encoding="utf-8")
    if have_knime and passed:
        folder, source = KNIME_OUT_DIR, "KNIME workflow exports (knime_outputs/), parity check PASS"
    else:
        reason = ("KNIME exports not found" if not have_knime
                  else "KNIME exports present but the parity check has not passed")
        folder, source = REFERENCE_OUT_DIR, f"Python reference of the KNIME workflow ({reason})"
        from reference_python.turbofan_reference import run
        run(fd, folder)                       # always fresh, so it reflects the current config
    tables = {f.replace(".csv", ""): pd.read_csv(folder / f"{name}_{f}") for f in OUTPUT_FILES}
    for t in tables.values():
        t.columns = [c.strip() for c in t.columns]
    return tables, source


def train_label_mean(fd: str) -> float:
    """Average capped RUL label over all training rows (the 'predict the average' baseline)."""
    train = load_cmapss(fd, "train")
    left = train.groupby("unit_number")["time_in_cycles"].transform("max") - train["time_in_cycles"]
    return float(left.clip(upper=RUL_CAP).mean())


def naive_detection(fd: str) -> dict:
    """What happens if operating states are ignored: one baseline for all readings."""
    train = load_cmapss(fd, "train")
    out = {}
    for label, state in (("states ignored", 0), ("per state", None)):
        df = train.assign(state=0 if state == 0 else train["op_setting_1"].round().astype(int).abs())
        base = state_baseline(df, INFORMATIVE_SENSORS, "state", df["time_in_cycles"] <= HEALTHY_CYCLES)
        hi = health_index(state_zscores(df, base, INFORMATIVE_SENSORS, "state"))
        left = df.groupby("unit_number")["time_in_cycles"].transform("max") - df["time_in_cycles"]
        out[label] = {"healthy_flagged": float((hi[df.time_in_cycles.between(31, 60)] > HEALTH_FLAG_Z).mean()),
                      "near_failure_flagged": float((hi[left <= 10] > HEALTH_FLAG_Z).mean())}
    return out


def analyse_turbofan(fd: str, run_dir: Path) -> dict:
    t, source = load_model_outputs(fd)
    pred, test_h = t["test_predictions"], t["test_health"]
    # health-index trend: slope per cycle over each engine's last 10 cycles
    def slope(g):
        g = g.tail(10)
        return float(np.polyfit(g["time_in_cycles"], g["health_index"], 1)[0]) if len(g) > 2 else 0.0
    trend = test_h.sort_values("time_in_cycles").groupby("unit_number").apply(slope, include_groups=False)
    units = pred.assign(hi_trend=pred["unit_number"].map(trend)).copy()
    units["rul"] = units["predicted_rul"].clip(lower=0)
    units["health_state"] = np.select(
        [units["rul"] <= RUL_GROUND, (units["rul"] <= RUL_MONITOR) | (units["health_index"] > HEALTH_FLAG_Z)],
        ["critical", "degrading"], "healthy")
    err = units["predicted_rul"] - np.minimum(units["true_rul"], RUL_CAP)
    metrics = {"rmse_capped": float(np.sqrt((err ** 2).mean())), "mae_capped": float(err.abs().mean()),
               "rmse_raw": float(np.sqrt(((units["predicted_rul"] - units["true_rul"]) ** 2).mean())),
               # baseline: predict the average training label for every engine
               "predict_mean_rmse": float(np.sqrt(((np.minimum(units["true_rul"], RUL_CAP)
                                                     - train_label_mean(fd)) ** 2).mean())),
               "engines": int(len(units))}
    charts = _turbofan_charts(fd, t, units, run_dir)
    return {"kind": "turbofan", "fd": fd, "source": source, "units": units, "metrics": metrics,
            "states_effect": naive_detection(fd), "charts": charts}


def _turbofan_charts(fd, t, units, run_dir) -> list:
    name = fd.lower()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    th = t["train_health"]
    for u in th["unit_number"].unique()[:6]:
        g = th[th.unit_number == u]
        ax[0].plot(g["time_in_cycles"].max() - g["time_in_cycles"], g["health_index"], lw=1)
    ax[0].invert_xaxis()
    ax[0].axhline(HEALTH_FLAG_Z, color="crimson", ls="--", lw=1, label="flag level (mean |z| = 3)")
    ax[0].set(title=f"{fd}: health index of 6 training engines", xlabel="cycles before failure",
              ylabel="health index (mean |z| vs own state)")
    ax[0].legend(frameon=False)
    ax[1].scatter(np.minimum(units["true_rul"], RUL_CAP), units["predicted_rul"], s=10, alpha=.6)
    ax[1].plot([0, RUL_CAP], [0, RUL_CAP], color="grey", lw=1)
    ax[1].set(title=f"{fd}: predicted vs true RUL ({len(units)} test engines)",
              xlabel="true RUL (capped at 125)", ylabel="predicted RUL")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = run_dir / f"{name}_health_and_rul.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return [path.name]


# ---------------------------------------------------------------- bearings (FFT branch)
def analyse_bearing_stream(run_dir: Path) -> dict:
    X, meta = load_bearing_windows()
    windows, summary = analyse_bearings(X, meta, by_state=True)
    naive, _ = analyse_bearings(X, meta, by_state=False)
    healthy_test = (windows.label == "normal") & (windows.role == "test")
    effect = {
        "per state": {"healthy_flagged": float(windows.loc[healthy_test, "flag"].mean()),
                      "faulty_flagged": float(windows.loc[windows.label != "normal", "flag"].mean())},
        "states ignored": {"healthy_flagged": float(naive.loc[healthy_test, "flag"].mean()),
                           "faulty_flagged": float(naive.loc[naive.label != "normal", "flag"].mean())},
    }
    summary = summary.copy()
    summary["unit_number"] = summary["file"]
    summary["health_state"] = np.select([summary.flagged_share >= 0.5, summary.flagged_share >= 0.1],
                                        ["faulty", "suspect"], "healthy")
    correct = (summary["health_state"] == "healthy") == (summary["label"] == "normal")
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for label, colour in (("normal", "#2a7"), ("ball", "#e80"), ("inner_race", "#c33")):
        d = windows[windows.label == label]
        ax.scatter(d["load"] + np.random.default_rng(0).uniform(-.15, .15, len(d)), d["hf_band_ratio"],
                   s=8, alpha=.5, color=colour, label=label)
    ax.set(xticks=[0, 1, 2, 3], xlabel="motor load (hp) = operating state",
           ylabel="share of energy in 2-6 kHz (FFT)", title="Bearings: healthy level shifts with load")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = run_dir / "bearing_fft_by_load.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return {"kind": "bearing", "units": summary, "states_effect": effect, "charts": [path.name],
            "metrics": {"recordings": int(len(summary)), "recordings_correct": int(correct.sum())},
            "source": "engine/bearing_analysis.py (SciPy FFT)"}


# ---------------------------------------------------------------- report
def markdown(results: dict, review: Review) -> str:
    parts = []
    for name, r in results.items():
        e = r["states_effect"]
        if r["kind"] == "turbofan":
            m, u = r["metrics"], r["units"]
            worst = u.nsmallest(10, "rul")[["unit_number", "state", "health_index", "hi_trend", "rul", "true_rul"]]
            parts.append(f"""
## {name} (z-score branch)

Source of the model results: **{r['source']}**.

**Remaining useful life on NASA's {m['engines']} test engines**

| Measure | Value |
|---|---|
| RMSE (true RUL capped at 125, standard practice) | **{m['rmse_capped']:.1f} cycles** |
| MAE (capped) | {m['mae_capped']:.1f} cycles |
| RMSE against uncapped truth | {m['rmse_raw']:.1f} cycles |
| Baseline: predict the average training label for every engine | {m['predict_mean_rmse']:.1f} cycles |

**Why operating states matter (training engines, flag = health index > 3)**

| Baseline | Healthy readings flagged (cycles 31-60) | Readings flagged in the last 10 cycles before failure |
|---|---|---|
| One baseline, states ignored | {e['states ignored']['healthy_flagged']:.1%} | {e['states ignored']['near_failure_flagged']:.1%} |
| One baseline per operating state | {e['per state']['healthy_flagged']:.1%} | {e['per state']['near_failure_flagged']:.1%} |

**Fleet health:** {(u.health_state == 'critical').sum()} critical, {(u.health_state == 'degrading').sum()} degrading,
{(u.health_state == 'healthy').sum()} healthy.

**10 engines with the least remaining life**

{_table(worst.round(2))}

![health and RUL]({r['charts'][0]})
""")
        else:
            s = r["units"]
            parts.append(f"""
## {name} (FFT branch)

Source: **{r['source']}**. Each 4,096-sample window was turned into FFT features
(share of energy in 2-6 kHz, spectral centroid, RMS) and compared with healthy windows
recorded at the same motor load. Only held-out windows are scored.

| Baseline | Healthy windows flagged | Faulty windows flagged |
|---|---|---|
| One baseline (load 0 only), states ignored | {e['states ignored']['healthy_flagged']:.1%} | {e['states ignored']['faulty_flagged']:.1%} |
| One baseline per load state | {e['per state']['healthy_flagged']:.1%} | {e['per state']['faulty_flagged']:.1%} |

Recordings classified correctly (healthy vs not healthy): **{r['metrics']['recordings_correct']} of {r['metrics']['recordings']}**.

{_table(s[['file', 'label', 'load', 'rpm', 'windows', 'flagged_share', 'health_state']].round(2))}

![bearing FFT by load]({r['charts'][0]})
""")
    return "\n".join(parts) + f"\n## Reviewer ({review.source})\n\n{review.explanation}\n"


def _table(df: pd.DataFrame) -> str:
    head = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False))


def evidence_text(results: dict) -> str:
    lines = []
    for name, r in results.items():
        if r["kind"] == "turbofan":
            u = r["units"]
            lines.append(f"{name}: RUL RMSE {r['metrics']['rmse_capped']:.1f} cycles; "
                         f"{(u.health_state == 'critical').sum()} critical, {(u.health_state == 'degrading').sum()} degrading; "
                         f"states ignored -> near-failure readings flagged "
                         f"{r['states_effect']['states ignored']['near_failure_flagged']:.0%}, per state "
                         f"{r['states_effect']['per state']['near_failure_flagged']:.0%}")
        else:
            e = r["states_effect"]
            lines.append(f"{name}: healthy windows flagged {e['per state']['healthy_flagged']:.0%} per state vs "
                         f"{e['states ignored']['healthy_flagged']:.0%} with states ignored; faulty flagged "
                         f"{e['per state']['faulty_flagged']:.0%}")
    return "Analysis results:\n" + "\n".join(lines)
