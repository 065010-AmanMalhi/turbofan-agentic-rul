"""Strategy selector that decides between z-score, FFT, or both per sensor thread."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from engine.fft import compute_fft_features
from engine.zscore import compute_zscore_features


class StrategyDecision(BaseModel):
    """Selected signal-analysis strategy and quantitative rationale for a thread."""

    strategy: Literal["zscore", "fft", "both"]
    rationale: str
    periodicity_score: float
    drift_score: float


def select_strategy(df: pd.DataFrame, sensor_cols: list[str]) -> StrategyDecision:
    """Inspect thread drift and periodicity to choose ``zscore``, ``fft``, or ``both``.

    - High monotonic drift / level shifts -> ``zscore`` excels at catching baseline departures.
    - Strong oscillatory / high-frequency energy -> ``fft`` excels at isolating spectral shifts.
    - Both present (common in degrading turbofans) -> ``both``.
    """
    if df.empty or not sensor_cols or len(df) < 4:
        return StrategyDecision(
            strategy="zscore",
            rationale="Short thread (< 4 cycles); defaulting to baseline z-score.",
            periodicity_score=0.0,
            drift_score=0.0,
        )

    z_res = compute_zscore_features(df, sensor_cols)
    drift_score = min(1.0, z_res.max_abs_z / 5.0)

    # Pick the highest-variance non-constant sensor to probe frequency-domain behavior.
    variances = df[sensor_cols].var(numeric_only=True).fillna(0.0)
    top_sensor = str(variances.idxmax())
    fft_res = compute_fft_features(df[top_sensor].to_numpy(dtype=float))

    # Low normalized spectral entropy with non-trivial peak power indicates strong periodicity.
    periodicity_score = (
        max(0.0, min(1.0, 1.0 - fft_res.spectral_entropy))
        if fft_res.peak_power > 1e-6
        else 0.0
    )

    high_drift = z_res.max_abs_z >= 2.0
    strong_periodic = periodicity_score >= 0.35 or fft_res.high_freq_ratio >= 0.30

    if high_drift and strong_periodic:
        strategy: Literal["zscore", "fft", "both"] = "both"
        rationale = (
            f"Detected both baseline drift (max_abs_z={z_res.max_abs_z:.2f}) and "
            f"spectral structure on {top_sensor} (periodicity={periodicity_score:.2f}); running both."
        )
    elif strong_periodic:
        strategy = "fft"
        rationale = (
            f"Dominant oscillatory/high-frequency activity on {top_sensor} "
            f"(freq={fft_res.dominant_frequency:.3f}, periodicity={periodicity_score:.2f}); selecting FFT."
        )
    else:
        strategy = "zscore"
        rationale = (
            f"Signal is primarily level/trend-driven (max_abs_z={z_res.max_abs_z:.2f}, "
            f"periodicity={periodicity_score:.2f}); z-score is sufficient."
        )

    return StrategyDecision(
        strategy=strategy,
        rationale=rationale,
        periodicity_score=float(periodicity_score),
        drift_score=float(drift_score),
    )
