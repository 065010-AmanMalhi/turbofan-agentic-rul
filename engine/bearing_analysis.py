"""
engine/bearing_analysis.py
--------------------------
The FFT branch, used for the bearing vibration stream.

Steps
1. FFT features for every 4,096-sample window (engine/fft.py).
2. Baseline per load state from the healthy "baseline" windows only (20 per load).
3. z-score of every window's features against the baseline of its own load.
4. A window is flagged when any feature is more than 3 standard deviations from normal.
5. Summary per recording (file): share of windows flagged, mean features.

Functions
- window_features(X, meta)            -> one row per window: meta + FFT features
- analyse_bearings(X, meta, by_state) -> (windows table with z and flag, per-file summary)
  by_state=False builds ONE baseline from load 0 only; it exists to show in the report
  what goes wrong when operating states are ignored.
"""

import numpy as np
import pandas as pd

from config import BEARING_FS, HEALTH_FLAG_Z
from engine.fft import fft_features
from engine.zscore import state_baseline, state_zscores

FEATURES = ["hf_band_ratio", "spectral_centroid_hz", "rms_g"]


def window_features(X: np.ndarray, meta: pd.DataFrame) -> pd.DataFrame:
    feats = pd.DataFrame([fft_features(w, BEARING_FS) for w in X], index=meta.index)
    return pd.concat([meta, feats], axis=1)


def analyse_bearings(X: np.ndarray, meta: pd.DataFrame, by_state: bool = True):
    df = window_features(X, meta)
    # the "state" of a bearing window is the motor load it ran at
    df["state"] = df["load"] if by_state else 0
    healthy = (df["label"] == "normal") & (df["role"] == "baseline")
    if not by_state:
        healthy &= df["load"] == 0
    base = state_baseline(df, FEATURES, "state", healthy)
    z = state_zscores(df, base, FEATURES, "state").add_prefix("z_")
    df = pd.concat([df, z], axis=1)
    df["max_abs_z"] = z.abs().max(axis=1)
    df["flag"] = df["max_abs_z"] > HEALTH_FLAG_Z
    scored = df[df["role"] == "test"]           # never judge a window that built the baseline
    summary = (scored.groupby(["file", "label", "load", "rpm"], as_index=False)
               .agg(windows=("flag", "size"), flagged_share=("flag", "mean"),
                    hf_band_ratio=("hf_band_ratio", "mean"), max_abs_z=("max_abs_z", "median")))
    return df, summary
