"""
engine/zscore.py
----------------
State-aware z-scores: each reading is compared with the normal values of ITS OWN
operating state, never with one global average.

    z = (reading - mean of healthy readings in the same state) / their standard deviation

z = 0 means "exactly normal for this state"; |z| = 3 means "3 standard deviations away".

Functions
- state_baseline(df, sensors, state_col, healthy_mask) -> long table [state, sensor, mean, std]
- state_zscores(df, baseline, sensors, state_col)      -> DataFrame of z, one column per sensor
- health_index(z)                                      -> Series: mean |z| over all sensors

The baseline is a long table on purpose: it is exactly what KNIME's GroupBy node outputs
after an Unpivot, so the KNIME and Python results can be compared row by row.
Standard deviation is the sample version (divide by n - 1), the same as KNIME's GroupBy.
"""

import numpy as np
import pandas as pd


def state_baseline(df: pd.DataFrame, sensors: list, state_col: str, healthy_mask) -> pd.DataFrame:
    """Mean and standard deviation of every sensor, per state, using healthy rows only."""
    healthy = df.loc[np.asarray(healthy_mask, dtype=bool), [state_col] + sensors]
    long = healthy.melt(id_vars=state_col, var_name="sensor", value_name="value")   # = KNIME Unpivot
    base = long.groupby([state_col, "sensor"])["value"].agg(mean="mean", std="std").reset_index()
    return base.rename(columns={state_col: "state"})


def state_zscores(df: pd.DataFrame, baseline: pd.DataFrame, sensors: list, state_col: str) -> pd.DataFrame:
    """z-score of every reading against the baseline of its own state."""
    z = pd.DataFrame(index=df.index)
    for sensor in sensors:
        b = baseline[baseline["sensor"] == sensor].set_index("state")
        mean = df[state_col].map(b["mean"])
        std = df[state_col].map(b["std"])
        value = (df[sensor] - mean) / std
        # a sensor that never moved in the healthy period (std 0 or missing) cannot
        # tell us anything: its z is defined as 0 instead of infinity
        z[sensor] = value.where(std > 1e-12, 0.0).fillna(0.0)
    return z


def health_index(z: pd.DataFrame) -> pd.Series:
    """One number per reading: the average distance from normal over all sensors."""
    return z.abs().mean(axis=1)
