"""Explainable z-score anomaly feature extractor using scikit-learn and NumPy."""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.preprocessing import StandardScaler


class ZScoreResult(BaseModel):
    """Summary statistics of standardized sensor deviations across a thread."""

    max_abs_z: float
    mean_abs_z: float
    anomaly_fraction: float
    flagged_sensors: list[str]
    per_sensor_max_z: dict[str, float]


def compute_zscore_features(
    df: pd.DataFrame,
    sensor_cols: list[str],
    window: int = 15,
    z_threshold: float = 2.5,
) -> ZScoreResult:
    """Compute baseline-standardized z-scores per sensor and flag anomalous excursions.

    Each sensor column is standardized against its early healthy baseline window
    (or the full series when the thread is shorter than ``window``). Zero-variance
    sensors are explicitly clamped to ``0.0`` so constant CMAPSS channels never
    produce ``NaN`` or ``Inf``.
    """
    if df.empty or not sensor_cols:
        return ZScoreResult(
            max_abs_z=0.0,
            mean_abs_z=0.0,
            anomaly_fraction=0.0,
            flagged_sensors=[],
            per_sensor_max_z={},
        )

    # Use the first `window` cycles as the healthy baseline when available;
    # for short threads (< window), fall back to the entire available series.
    baseline_len = min(len(df), max(window, 1))
    baseline_df = df[sensor_cols].iloc[:baseline_len]

    # Fit scikit-learn StandardScaler on the baseline slice to capture mean and std.
    scaler = StandardScaler()
    scaler.fit(baseline_df.to_numpy(dtype=float))

    # Guard against constant sensors where scale_ == 0 (or near-zero); replace 0 with 1
    # so division leaves zero-centered values at 0.0 instead of NaN/Inf.
    safe_scale = np.where(scaler.scale_ < 1e-12, 1.0, scaler.scale_)
    values = df[sensor_cols].to_numpy(dtype=float)
    z_matrix = (values - scaler.mean_) / safe_scale

    # Zero out any column whose baseline standard deviation was effectively zero.
    zero_var_mask = scaler.scale_ < 1e-12
    z_matrix[:, zero_var_mask] = 0.0

    abs_z = np.abs(z_matrix)
    per_sensor_max = {
        col: float(np.max(abs_z[:, idx])) for idx, col in enumerate(sensor_cols)
    }
    flagged = [col for col, val in per_sensor_max.items() if val >= z_threshold]
    anomaly_fraction = float(np.mean(abs_z >= z_threshold))

    return ZScoreResult(
        max_abs_z=float(np.max(abs_z)),
        mean_abs_z=float(np.mean(abs_z)),
        anomaly_fraction=anomaly_fraction,
        flagged_sensors=flagged,
        per_sensor_max_z=per_sensor_max,
    )
