import numpy as np
import pandas as pd
from engine.zscore import compute_zscore_features
from engine.fft import compute_fft_features
from engine.strategy_selector import select_strategy


def test_zscore_handles_zero_variance_and_short_thread():
    df = pd.DataFrame({"s1": [5.0, 5.0, 5.0, 5.0], "s2": [1.0, 1.1, 1.0, 8.0]})
    res = compute_zscore_features(df, ["s1", "s2"], window=15)
    assert res.per_sensor_max_z["s1"] == 0.0
    assert np.isfinite(res.max_abs_z)


def test_fft_detects_dominant_frequency_and_handles_constant():
    t = np.arange(64)
    sig = np.sin(2 * np.pi * 0.125 * t)
    res = compute_fft_features(sig, sample_rate=1.0)
    assert abs(res.dominant_frequency - 0.125) < 0.02
    const_res = compute_fft_features(np.ones(4), sample_rate=1.0)
    assert const_res.peak_power == 0.0


def test_strategy_selector_returns_valid_strategy():
    t = np.arange(60)
    df = pd.DataFrame({"s1": np.sin(2 * np.pi * 0.2 * t), "s2": np.linspace(0, 10, 60)})
    decision = select_strategy(df, ["s1", "s2"])
    assert decision.strategy in ("zscore", "fft", "both")
