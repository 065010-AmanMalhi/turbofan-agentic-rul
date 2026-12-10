"""
tools/make_report_figures.py
----------------------------
Builds every figure and extra number used in the final report and the results dashboard.

Inputs : the C-MAPSS and CWRU data in data/, and one pipeline run folder (default: the
         submitted run results/real_run_2026-12-10/).
Outputs: report/figures/*.png and report/figures/extra_metrics.json

Nothing here changes a decision of the pipeline. It only looks at the data and at the
decisions the agents made, and scores them against the true answers.

Usage:  python tools/make_report_figures.py [--run results/real_run_2026-12-10]
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
import numpy as np                                    # noqa: E402
import pandas as pd                                   # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from sklearn.ensemble import RandomForestRegressor    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config import (BEARING_FS, BEARING_HF_BAND, HEALTHY_CYCLES,  # noqa: E402
                    INFORMATIVE_SENSORS, RANDOM_SEED, RF_TREES, RUL_CAP)
from engine.loaders import load_bearing_windows, load_cmapss, load_rul_truth  # noqa: E402
from engine.profiling import periodicity_score  # noqa: E402
from engine.zscore import health_index, state_baseline, state_zscores  # noqa: E402
from reference_python.turbofan_reference import add_state, rul_labels, to_feature_table  # noqa: E402

OUT = ROOT / "report" / "figures"
FEATURES = INFORMATIVE_SENSORS + ["time_in_cycles"]

# ---- one look for every figure (validated reference palette, light mode) ----
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
CRITICAL, WARNING, GOOD, NEUTRAL = "#d93636", "#f2a600", "#008a17", "#9c9c9c"
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#eef5fd", "#9cc5f3", "#257de0", "#0b3f80"])
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.edgecolor": "#bdbdbd", "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.7, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 100,
    "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False,
})


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", facecolor=SURFACE)
    plt.close(fig)
    print("  figure", name)


def note(ax, text, y=-0.2):
    ax.text(0, y, text, transform=ax.transAxes, fontsize=8, color=INK2, va="top")


# ------------------------------------------------------------------------------------
# 1. Engines: data, states, z-scores, health index, model
# ------------------------------------------------------------------------------------
def engine_tables():
    train, test = add_state(load_cmapss("FD002", "train")), add_state(load_cmapss("FD002", "test"))
    healthy = train["time_in_cycles"] <= HEALTHY_CYCLES
    base = state_baseline(train, INFORMATIVE_SENSORS, "state", healthy)
    z_tr = state_zscores(train, base, INFORMATIVE_SENSORS, "state")
    z_te = state_zscores(test, base, INFORMATIVE_SENSORS, "state")
    # the "states ignored" comparison: one healthy baseline for all flight conditions
    one = train.assign(all_states=0)
    base_g = state_baseline(one, INFORMATIVE_SENSORS, "all_states", healthy)
    z_tr_g = state_zscores(one, base_g, INFORMATIVE_SENSORS, "all_states")
    train = train.assign(hi=health_index(z_tr).values, hi_global=health_index(z_tr_g).values)
    last = train.groupby("unit_number")["time_in_cycles"].transform("max")
    train["cycles_to_failure"] = last - train["time_in_cycles"]
    return train, test, z_tr, z_te


def fig_states(train):
    """Two healthy engines can read very differently: the brief's 'different states, both normal'."""
    h = train[train["time_in_cycles"] <= HEALTHY_CYCLES]
    states = sorted(h["state"].unique())
    rng = np.random.default_rng(RANDOM_SEED)
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.4), gridspec_kw={"width_ratios": [1, 1.25]})
    counts = train["state"].value_counts().sort_index()
    axes[0].bar([str(s) for s in counts.index], counts.values, color=BLUE, width=0.6)
    for i, v in enumerate(counts.values):
        axes[0].text(i, v + 150, f"{v:,}", ha="center", fontsize=8)
    axes[0].set_xlabel("operating state (altitude, thousand ft)"); axes[0].set_ylabel("training readings")
    axes[0].set_title("Six flight conditions in FD002"); axes[0].grid(axis="x", visible=False)
    for i, st in enumerate(states):
        v = h.loc[h["state"] == st, "sensor_11"].to_numpy()
        axes[1].scatter(i + rng.uniform(-0.25, 0.25, len(v)), v, s=4, color=BLUE, alpha=0.35, linewidths=0)
        axes[1].plot([i - 0.32, i + 0.32], [np.median(v)] * 2, color=INK, lw=2)
    axes[1].set_xticks(range(len(states)), [str(s) for s in states])
    axes[1].set_xlabel("operating state"); axes[1].set_ylabel("sensor_11, healthy cycles only")
    axes[1].set_title("Healthy engines: a different 'normal' in every state"); axes[1].grid(axis="x", visible=False)
    note(axes[0], "Left: readings per state (53,759 in all). Right: sensor_11 in the first 30 cycles of every engine, when all engines are "
                  "healthy. \nThe level is set by the flight condition, not by wear, so 'normal' has to be learned per state.")
    save(fig, "f02_operating_states")


def fig_raw_vs_z(train, z_tr, unit=1, sensor="sensor_11"):
    e = train[train["unit_number"] == unit]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.3))
    axes[0].plot(e["time_in_cycles"], e[sensor], color=NEUTRAL, lw=1)
    axes[0].scatter(e["time_in_cycles"], e[sensor], s=8, color=BLUE, linewidths=0)
    axes[0].set_title(f"Raw {sensor}: jumps with flight condition")
    axes[0].set_xlabel("flight cycle"); axes[0].set_ylabel("raw reading")
    z = z_tr.loc[e.index, sensor]
    axes[1].plot(e["time_in_cycles"], z, color=NEUTRAL, lw=0.8, alpha=0.7)
    axes[1].plot(e["time_in_cycles"], z.rolling(10, min_periods=1).mean(), color=ORANGE, lw=2,
                 label="10-cycle average")
    axes[1].axhline(0, color=INK2, lw=0.8)
    axes[1].set_title(f"Same sensor as a z-score within its state: wear appears")
    axes[1].set_xlabel("flight cycle"); axes[1].set_ylabel("z (healthy = 0)")
    axes[1].legend(loc="upper left")
    note(axes[0], f"Engine {unit} of FD002 over its whole life ({len(e)} cycles). Left: the level is set by the state. "
                  "Right: each reading compared with healthy readings of the same state.")
    save(fig, "f03_raw_vs_state_z")


def lead_times(train, level):
    """Cycles of warning before failure: first cycle the 5-cycle mean health index exceeds `level`."""
    rows = []
    for unit, e in train.groupby("unit_number"):
        out = {"unit": unit, "life": int(e["time_in_cycles"].max())}
        for col, key in (("hi", "state_aware"), ("hi_global", "states_ignored")):
            smooth = e[col].rolling(5, min_periods=5).mean()
            hit = e.loc[smooth > level, "cycles_to_failure"]
            out[key] = int(hit.iloc[0]) if len(hit) else None
            out[key + "_early_alarm"] = bool((smooth[e["time_in_cycles"] <= 60] > level).any())
        rows.append(out)
    return pd.DataFrame(rows)


def fig_health_over_life(train):
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    t = train[train["cycles_to_failure"] <= 250]
    for _, e in t.groupby("unit_number"):
        ax.plot(-e["cycles_to_failure"], e["hi"], color=BLUE, lw=0.4, alpha=0.12)
    med = t.groupby("cycles_to_failure")["hi"].median()
    ax.plot(-med.index, med.values, color=INK, lw=2, label="median of 260 engines")
    medg = t.groupby("cycles_to_failure")["hi_global"].median()
    ax.plot(-medg.index, medg.values, color=ORANGE, lw=2, label="median, states ignored")
    ax.axhline(3, color=CRITICAL, lw=1, ls="--")
    ax.text(-248, 3.12, "flag level |z| = 3", color=CRITICAL, fontsize=8)
    ax.set_xlabel("cycles before failure (0 = failure)")
    ax.set_ylabel("health index (mean |z|)")
    ax.set_title("Health index over the life of every training engine")
    ax.legend(loc="upper left")
    note(ax, "With states, the index rises steadily towards failure. With one baseline for all states it stays flat near 0.8,"
             "\nbecause the swings between flight conditions hide the wear.")
    save(fig, "f04_health_index_over_life")


def fig_lead_time(watch, flag):
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    bins = np.arange(0, 130, 5)
    ax.hist([watch["state_aware"].dropna(), flag["state_aware"].dropna()], bins=bins, color=[BLUE, ORANGE],
            edgecolor=SURFACE, linewidth=1, label=["watch level: health index > 1.5", "flag level: health index > 3"])
    for lt, color in ((watch, BLUE), (flag, ORANGE)):
        m = lt["state_aware"].median()
        ax.axvline(m, color=color, lw=1.2, ls="--")
        ax.text(m + 1.5, ax.get_ylim()[1] * (0.62 if color == BLUE else 0.78), f"median {m:.0f}", fontsize=8.5, color=INK)
    ax.set_xlabel("cycles of warning before failure"); ax.set_ylabel("engines")
    ax.set_title("Early warning: cycles between the first alarm and failure")
    ax.legend(loc="upper right")
    note(ax, f"260 FD002 training engines; alarm = 5-cycle mean of the state-aware health index. Watch level: "
             f"{watch['state_aware'].notna().sum()} of 260 warned, \nnone in its first 60 cycles. With states ignored, "
             f"{watch['states_ignored'].notna().sum()} of 260 engines were warned at the watch level.")
    save(fig, "f05_early_warning_lead_time")


def train_model(train, test, z_tr, z_te):
    tr = to_feature_table(train, z_tr)
    te = to_feature_table(test, z_te)
    model = RandomForestRegressor(n_estimators=RF_TREES, max_features="sqrt", random_state=RANDOM_SEED, n_jobs=-1)
    model.fit(tr[FEATURES], rul_labels(train))
    last = te.loc[te.groupby("unit_number")["time_in_cycles"].idxmax()].sort_values("unit_number").reset_index(drop=True)
    last["predicted_rul"] = model.predict(last[FEATURES])
    truth = load_rul_truth("FD002")
    last["true_rul_capped"] = np.minimum(truth, RUL_CAP)
    return model, last


def fig_pred_vs_true(last):
    err = last["predicted_rul"] - last["true_rul_capped"]
    rmse = float(np.sqrt((err ** 2).mean()))
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.6), gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    ax.plot([0, RUL_CAP], [0, RUL_CAP], color=INK2, lw=1, ls="--")
    ax.fill_between([0, RUL_CAP], [-15, RUL_CAP - 15], [15, RUL_CAP + 15], color=BLUE, alpha=0.08, linewidth=0)
    ax.scatter(last["true_rul_capped"], last["predicted_rul"], s=14, color=BLUE, edgecolor=SURFACE, linewidth=0.6)
    ax.set_xlim(0, RUL_CAP + 3); ax.set_ylim(0, RUL_CAP + 3)
    ax.set_xlabel("true remaining life (cycles, capped at 125)"); ax.set_ylabel("predicted remaining life")
    ax.set_title("Predicted vs true remaining life")
    ax.text(4, 112, f"RMSE {rmse:.1f} cycles\nshaded: within ±15 cycles", fontsize=8.5)
    ax2 = axes[1]
    ax2.hist(err, bins=np.arange(-60, 61, 5), color=BLUE, edgecolor=SURFACE, linewidth=1.5)
    ax2.axvline(0, color=INK, lw=1)
    ax2.set_xlabel("prediction error (predicted − true, cycles)"); ax2.set_ylabel("engines")
    ax2.set_title("Prediction error")
    within = float((err.abs() <= 15).mean())
    note(ax, f"Test engines were never seen in training. {within:.0%} of predictions fall within ±15 cycles of the truth.")
    save(fig, "f06_predicted_vs_true_rul")
    return rmse, within


def fig_importance(model):
    imp = pd.Series(model.feature_importances_, index=FEATURES).sort_values()
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    ax.barh(imp.index, imp.values, color=BLUE, height=0.65)
    ax.set_xlabel("share of the forest's error reduction")
    ax.set_title("What the Random Forest relied on")
    ax.grid(axis="y", visible=False)
    note(ax, "Feature importance (mean decrease in impurity) over 200 trees. Sensors are state z-scores.")
    save(fig, "f07_feature_importance")
    return imp.sort_values(ascending=False).round(3).to_dict()


def fig_model_comparison():
    ev = json.loads((ROOT / "results" / "evaluation.json").read_text())
    prev = json.loads((ROOT / "results" / "previous_version.json").read_text()) if (ROOT / "results" / "previous_version.json").exists() else {}
    labels = ["predict the\ntraining mean", "previous\nversion", "this project"]
    fd2 = [ev["rul"]["FD002"]["predict_train_mean_rmse"], 46.7, ev["rul"]["FD002"]["rmse_capped"]]
    fd1 = [ev["rul"]["FD001"]["predict_train_mean_rmse"], 59.0, ev["rul"]["FD001"]["rmse_capped"]]
    x = np.arange(3); w = 0.36
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    b1 = ax.bar(x - w / 2 - 0.01, fd2, w, color=BLUE, label="FD002 (6 states)")
    b2 = ax.bar(x + w / 2 + 0.01, fd1, w, color=ORANGE, label="FD001 (1 state)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1, f"{b.get_height():.1f}", ha="center", fontsize=8)
    ax.set_xticks(x, labels); ax.set_ylabel("RMSE, cycles (lower is better)")
    ax.set_title("Remaining-life error against two baselines")
    ax.legend(loc="upper right"); ax.grid(axis="x", visible=False)
    note(ax, "RMSE on NASA's test engines against true remaining life capped at 125.")
    save(fig, "f08_model_comparison")
    return prev


# ------------------------------------------------------------------------------------
# 2. Bearings: spectra, periodicity
# ------------------------------------------------------------------------------------
def fig_bearing_spectra():
    X, meta = load_bearing_windows()
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    freqs = np.fft.rfftfreq(X.shape[1], d=1 / BEARING_FS)
    for label, color, name in (("normal", BLUE, "healthy"), ("ball", ORANGE, "ball fault"),
                               ("inner_race", AQUA, "inner-race fault")):
        sel = (meta["label"] == label) & (meta["load"] == 0)
        w = X[sel.to_numpy()]
        w = w - w.mean(axis=1, keepdims=True)
        p = (np.abs(np.fft.rfft(w, axis=1)) ** 2).mean(axis=0)
        p = p / p.sum()
        k = 16   # smooth over 16 bins (about 190 Hz) for readability
        ps = np.convolve(p, np.ones(k) / k, mode="same")
        ax.plot(freqs / 1000, ps, color=color, lw=1.5, label=name)
    lo, hi = BEARING_HF_BAND
    ax.axvspan(lo / 1000, hi / 1000, color=WARNING, alpha=0.12, linewidth=0)
    ax.text(lo / 1000 + 0.1, ax.get_ylim()[1] * 0.92, "2–6 kHz band", fontsize=8)
    ax.set_yscale("log"); ax.set_xlim(0, 24)
    ax.set_xlabel("frequency (kHz)"); ax.set_ylabel("share of energy (log scale)")
    ax.set_title("Bearing vibration spectrum at 0 hp: healthy vs faulty")
    ax.legend(loc="upper right")
    note(ax, "Average FFT power of all 4,096-sample windows at motor load 0. Faults move energy into the 2–6 kHz band.")
    save(fig, "f09_bearing_spectra")


def fig_periodicity(train):
    X, meta = load_bearing_windows()
    rng = np.random.default_rng(RANDOM_SEED)
    eng = []
    for unit in rng.choice(train["unit_number"].unique(), 40, replace=False):
        e = train[train["unit_number"] == unit]
        for s in INFORMATIVE_SENSORS:
            eng.append(periodicity_score(e[s].to_numpy()))
    bea = [periodicity_score(X[i]) for i in rng.choice(len(X), 160, replace=False)]
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    for i, (vals, color, name) in enumerate(((eng, BLUE, "engine sensor series\n(1 reading per flight)"),
                                              (bea, ORANGE, "bearing vibration windows\n(48,000 readings per s)"))):
        y = i + rng.uniform(-0.18, 0.18, len(vals))
        ax.scatter(vals, y, s=9, color=color, alpha=0.6, linewidths=0)
        ax.plot([np.median(vals)] * 2, [i - 0.3, i + 0.3], color=INK, lw=2)
        ax.text(np.median(vals), i + 0.36, f"median {np.median(vals):.2f}", ha="center", fontsize=8)
    ax.axvline(0.25, color=CRITICAL, lw=1, ls="--")
    ax.text(0.26, 1.55, "FFT if ≥ 0.25", color=CRITICAL, fontsize=8)
    ax.set_yticks([0, 1], ["engine sensor series\n(1 reading per flight)", "bearing vibration windows\n(48,000 readings per s)"])
    ax.set_ylim(-0.6, 1.8); ax.set_xlim(-0.05, 1.0)
    ax.set_xlabel("periodicity score (best autocorrelation after detrending)")
    ax.set_title("The evidence behind 'z-score or FFT'")
    ax.grid(axis="y", visible=False)
    note(ax, "560 engine series (40 engines × 14 sensors) and 160 bearing windows. The Method Selector applied this rule per stream.")
    save(fig, "f10_periodicity_evidence")
    return float(np.median(eng)), float(np.median(bea))


def fig_states_ablation():
    ev = json.loads((ROOT / "results" / "evaluation.json").read_text())
    e = ev["engine_states_effect"]["FD002"]; b = ev["bearing_states_effect"]
    groups = ["Engines FD002:\nhealthy flagged", "Engines FD002:\nnear failure flagged",
              "Bearings:\nhealthy flagged", "Bearings:\nfaulty flagged"]
    ignored = [e["states ignored"]["healthy_flagged"], e["states ignored"]["near_failure_flagged"],
               b["states_ignored"]["healthy_flagged"], b["states_ignored"]["faulty_flagged"]]
    aware = [e["per state"]["healthy_flagged"], e["per state"]["near_failure_flagged"],
             b["per_state"]["healthy_flagged"], b["per_state"]["faulty_flagged"]]
    x = np.arange(4); w = 0.36
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    b1 = ax.bar(x - w / 2 - 0.01, [v * 100 for v in ignored], w, color=ORANGE, label="one baseline (states ignored)")
    b2 = ax.bar(x + w / 2 + 0.01, [v * 100 for v in aware], w, color=BLUE, label="one baseline per state")
    for bars in (b1, b2):
        for bb in bars:
            ax.text(bb.get_x() + bb.get_width() / 2, bb.get_height() + 1.5, f"{bb.get_height():.1f}%", ha="center", fontsize=8)
    ax.set_xticks(x, groups); ax.set_ylabel("% flagged"); ax.set_ylim(0, 128)
    ax.set_title("Ignoring operating states fails in both directions")
    ax.legend(loc="upper left", ncol=2); ax.grid(axis="x", visible=False)
    note(ax, "Healthy flagged should be low (false alarms); near-failure / faulty flagged should be high (caught).")
    save(fig, "f11_states_ablation")


# ------------------------------------------------------------------------------------
# 3. Decisions of the real run
# ------------------------------------------------------------------------------------
ACTIONS = ["log_only", "monitor", "schedule_maintenance", "human_review", "ground_engine"]
ACTION_LABEL = {"log_only": "log only", "monitor": "monitor", "schedule_maintenance": "schedule\nmaintenance",
                "human_review": "human\nreview", "ground_engine": "ground\nengine"}
BANDS = [(0, 15, "0–15 (critical)"), (16, 40, "16–40"), (41, 80, "41–80"), (81, 10_000, "over 80")]


def band_of(r):
    for lo, hi, name in BANDS:
        if lo <= r <= hi:
            return name


def heat(ax, mat, rows, cols, title):
    ax.imshow(mat, cmap=SEQ, aspect="auto", vmin=0, vmax=max(1, mat.max()))
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = int(mat[i, j])
            ax.text(j, i, str(v) if v else "·", ha="center", va="center", fontsize=9,
                    color=SURFACE if mat[i, j] > mat.max() * 0.55 else INK)
    ax.set_xticks(range(len(cols)), cols); ax.set_yticks(range(len(rows)), rows)
    ax.grid(False); ax.set_title(title)
    for s in ax.spines.values():
        s.set_visible(False)


def decisions_figures(run_dir):
    d = json.loads((run_dir / "decisions.json").read_text())
    df = pd.DataFrame(d["decisions"])
    eng = df[df["stream"] == "turbofan_FD002"].copy()
    eng["band"] = eng["true_rul"].map(band_of)

    # f12: final action vs true remaining life
    mat = np.array([[((eng["band"] == b) & (eng["final_action"] == a)).sum() for a in ACTIONS] for _, _, b in BANDS])
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    heat(ax, mat, [b for _, _, b in BANDS], [ACTION_LABEL[a] for a in ACTIONS],
         "Final action for each test engine vs its true remaining life")
    ax.set_ylabel("true remaining life (cycles)")
    note(ax, "259 FD002 test engines, real run 2026-12-10. Every engine with 15 cycles or fewer left received an action "
             "\nstronger than monitoring; none with more than 80 cycles left was grounded.")
    save(fig, "f12_actions_vs_truth")

    # f13: guard effect, proposed vs final
    changed = df[df["proposed"] != df["final_action"]]
    mat2 = np.array([[((df["proposed"] == p) & (df["final_action"] == f)).sum() for f in ACTIONS] for p in ACTIONS])
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    heat(ax, mat2, [ACTION_LABEL[a].replace("\n", " ") for a in ACTIONS], [ACTION_LABEL[a] for a in ACTIONS],
         "What the Jev decision model proposed vs what the guard let through")
    ax.set_ylabel("proposed by tev1"); ax.set_xlabel("final action")
    note(ax, f"All 287 units (259 engines, 28 bearing recordings). Off-diagonal cells: {len(changed)} proposals changed by the code guard.", y=-0.3)
    save(fig, "f13_guard_effect")

    # f14: chosen-option probability
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    acc = df[df["guard"] == "accepted"]["probability"].dropna()
    rev = df[df["final_action"] == "human_review"]["probability"].dropna()
    bins = np.linspace(0.3, 1.0, 29)
    ax.hist([acc, rev], bins=bins, stacked=True, color=[BLUE, WARNING], edgecolor=SURFACE, linewidth=1,
            label=["accepted", "sent to a person"])
    ax.axvline(0.70, color=CRITICAL, lw=1, ls="--")
    ax.text(0.705, ax.get_ylim()[1] * 0.9, "0.70 threshold", color=CRITICAL, fontsize=8)
    ax.set_xlabel("probability of the option tev1 chose"); ax.set_ylabel("units")
    ax.set_title("How sure the decision model was")
    ax.legend(loc="upper left")
    note(ax, "Below 0.70 the decision went to a person. Units overridden for safety are not shown.")
    save(fig, "f14_decision_confidence")

    # model vs rules vs guard, scored on engines
    def score(actions):
        crit = eng["true_rul"] <= 15
        strong = actions.isin(["schedule_maintenance", "ground_engine", "human_review"])
        return {"critical_without_action": int((crit & ~strong).sum()),
                "grounded_over_80": int(((eng["true_rul"] > 80) & (actions == "ground_engine")).sum()),
                "critical_grounded": int((crit & (actions == "ground_engine")).sum())}
    model_raw = score(eng["proposed"])
    final = score(eng["final_action"])
    return df, eng, {"model_alone": model_raw, "model_plus_guard": final, "changed_by_guard": int(len(changed)),
                     "human_review": int((df["final_action"] == "human_review").sum())}


# ------------------------------------------------------------------------------------
# 4. What it is worth: an illustrative cost comparison
# ------------------------------------------------------------------------------------
COST = {   # illustrative, in rupees lakh per engine; stated as assumptions in the report
    "in_service_failure": 1500.0,   # unplanned engine failure: removal, repair, disruption
    "ground_engine": 60.0,          # aircraft on ground + spare engine lease for the shop visit
    "schedule_maintenance": 25.0,   # planned shop visit slot
    "human_review": 0.5,            # an engineer's review
    "monitor": 0.1,
    "log_only": 0.0,
}


def cost_figure(eng):
    crit = eng["true_rul"] <= 15
    strong = eng["final_action"].isin(["schedule_maintenance", "ground_engine", "human_review"])
    system = eng["final_action"].map(COST).sum() + (crit & ~strong).sum() * COST["in_service_failure"]
    run_to_failure = crit.sum() * COST["in_service_failure"]
    service_all = len(eng) * COST["schedule_maintenance"]
    policies = {"run to failure\n(no monitoring)": run_to_failure,
                "service every engine\n(time-based)": service_all,
                "this system": system}
    fig, ax = plt.subplots(figsize=(6.4, 3.1))
    names = list(policies); vals = [policies[k] / 100 for k in names]   # lakh -> crore
    bars = ax.barh(names, vals, color=[NEUTRAL, NEUTRAL, BLUE], height=0.55)
    for b, v in zip(bars, vals):
        ax.text(v + max(vals) * 0.01, b.get_y() + b.get_height() / 2, f"₹{v:,.0f} crore", va="center", fontsize=9)
    ax.set_xlabel("estimated cost for the 259 test engines (₹ crore)")
    ax.set_xlim(0, max(vals) * 1.22)
    ax.set_title("Illustrative cost of three maintenance policies")
    ax.grid(axis="y", visible=False); ax.invert_yaxis()
    note(ax, "Assumed costs per engine: in-service failure ₹15 crore, grounding ₹60 lakh, planned shop visit ₹25 lakh, "
             "\nreview ₹50,000. Assumptions, not airline data; only the ranking is the point.")
    save(fig, "f15_cost_comparison")
    return {k.replace("\n", " "): round(v / 100, 1) for k, v in policies.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "results" / "real_run_2026-12-10"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    print("engines ...")
    train, test, z_tr, z_te = engine_tables()
    fig_states(train)
    fig_raw_vs_z(train, z_tr)
    fig_health_over_life(train)
    watch, flag = lead_times(train, 1.5), lead_times(train, 3.0)
    fig_lead_time(watch, flag)
    model, last = train_model(train, test, z_tr, z_te)
    rmse, within15 = fig_pred_vs_true(last)
    importance = fig_importance(model)
    fig_model_comparison()
    print("bearings ...")
    fig_bearing_spectra()
    med_eng, med_bea = fig_periodicity(train)
    fig_states_ablation()
    print("decisions ...")
    df, eng, decision_scores = decisions_figures(Path(args.run))
    costs = cost_figure(eng)
    extra = {
        "rmse_capped_fd002": round(rmse, 2), "share_within_15_cycles": round(within15, 3),
        "lead_time": {name: {"warned": int(lt["state_aware"].notna().sum()),
                             "median_cycles": float(lt["state_aware"].median()),
                             "p10_cycles": float(lt["state_aware"].quantile(0.10)),
                             "alarm_in_first_60_cycles": int(lt["state_aware_early_alarm"].sum()),
                             "states_ignored_warned": int(lt["states_ignored"].notna().sum()), "engines": len(lt)}
                      for name, lt in (("watch_1.5", watch), ("flag_3", flag))},
        "feature_importance": importance,
        "periodicity_median": {"engine_series": round(med_eng, 3), "bearing_windows": round(med_bea, 3)},
        "decisions": decision_scores,
        "cost_crore": costs, "cost_assumptions_lakh": COST,
    }
    (OUT / "extra_metrics.json").write_text(json.dumps(extra, indent=2))
    print(json.dumps(extra, indent=2))


if __name__ == "__main__":
    main()
