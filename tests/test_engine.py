"""Tests for the analysis engine: profiling, method selection, states, z-scores, FFT."""
import numpy as np
import pandas as pd

from config import BEARING_FS, INFORMATIVE_SENSORS, OP_COLUMNS
from engine.fft import fft_features
from engine.loaders import load_bearing_windows, load_cmapss
from engine.profiling import count_operating_states, periodicity_score
from engine.states import fit_states
from engine.strategy import select_method
from engine.zscore import health_index, state_baseline, state_zscores

rng = np.random.default_rng(0)


# ---------------------------------------------------------------- profiling
def test_pure_sine_is_periodic():
    t = np.arange(4096)
    assert periodicity_score(np.sin(2 * np.pi * t / 37)) > 0.9


def test_trend_plus_noise_is_not_periodic():
    x = np.linspace(0, 5, 300) + rng.normal(0, 1, 300)
    assert periodicity_score(x) < 0.25


def test_constant_signal_scores_zero():
    assert periodicity_score(np.ones(100)) == 0.0


def test_operating_states_found_in_nasa_data():
    assert count_operating_states(load_cmapss("FD001", "train")[OP_COLUMNS]) == 1
    assert count_operating_states(load_cmapss("FD002", "train")[OP_COLUMNS]) == 6


# ---------------------------------------------------------------- method selection
def test_selector_needs_both_periodicity_and_enough_samples():
    assert select_method(0.80, 4096).method == "fft"
    assert select_method(0.10, 4096).method == "zscore"
    assert select_method(0.80, 100).method == "zscore"      # too short for FFT
    assert "0.25" in select_method(0.10, 4096).reason          # reason quotes the rule


# ---------------------------------------------------------------- states and z-scores
def test_zero_std_sensor_gives_zero_not_inf():
    df = pd.DataFrame({"state": [0, 0, 0, 0], "s": [5.0, 5.0, 5.0, 9.0]})
    base = state_baseline(df, ["s"], "state", df.index < 3)
    z = state_zscores(df, base, ["s"], "state")
    assert np.isfinite(z["s"]).all() and z["s"].iloc[3] == 0.0


def test_state_aware_health_index_has_no_false_alarms_on_fd002():
    train = load_cmapss("FD002", "train")
    model = fit_states(train[OP_COLUMNS], k=6)
    train["state"] = model.assign(train[OP_COLUMNS])
    healthy = train["time_in_cycles"] <= 30
    base = state_baseline(train, INFORMATIVE_SENSORS, "state", healthy)
    hi = health_index(state_zscores(train, base, INFORMATIVE_SENSORS, "state"))
    early = hi[train["time_in_cycles"].between(31, 60)]
    assert (early > 3).mean() < 0.01


def test_states_get_the_same_numbers_on_every_run():
    ops = load_cmapss("FD002", "train")[OP_COLUMNS]
    a, b = fit_states(ops, 6), fit_states(ops, 6)
    assert (a.assign(ops) == b.assign(ops)).all()


# ---------------------------------------------------------------- FFT
def test_fft_finds_a_1khz_tone():
    t = np.arange(4096) / BEARING_FS
    f = fft_features(np.sin(2 * np.pi * 1000 * t), BEARING_FS)
    assert abs(f["dominant_freq_hz"] - 1000) <= BEARING_FS / 4096    # within one bin


def test_fft_band_ratio_is_a_fraction():
    f = fft_features(rng.normal(size=4096), BEARING_FS)
    assert 0.0 <= f["hf_band_ratio"] <= 1.0


def test_faulty_bearings_have_more_high_frequency_energy():
    X, meta = load_bearing_windows()
    ratio = np.array([fft_features(w, BEARING_FS)["hf_band_ratio"] for w in X])
    assert ratio[meta.label.values != "normal"].mean() > ratio[meta.label.values == "normal"].mean()


# ---------------------------------------------------------------- bearing branch
def test_bearing_states_matter():
    from engine.bearing_analysis import analyse_bearings
    X, meta = load_bearing_windows()
    aware, _ = analyse_bearings(X, meta, by_state=True)
    naive, _ = analyse_bearings(X, meta, by_state=False)
    healthy_test = (aware.label == "normal") & (aware.role == "test")
    assert aware.loc[healthy_test, "flag"].mean() <= 0.05
    assert aware.loc[aware.label != "normal", "flag"].mean() >= 0.95
    assert naive.loc[healthy_test, "flag"].mean() >= 0.5      # ignoring load states fails
