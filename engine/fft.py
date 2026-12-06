"""Explainable Fast Fourier Transform (FFT) spectral feature extractor using SciPy."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel
from scipy.fft import rfft, rfftfreq


class FFTResult(BaseModel):
    """Frequency-domain summary extracted from a 1D sensor signal."""

    dominant_frequency: float
    peak_power: float
    spectral_entropy: float
    high_freq_ratio: float
    top_frequencies: list[float]


def compute_fft_features(signal: np.ndarray, sample_rate: float = 1.0) -> FFTResult:
    """Compute single-sided FFT power spectrum and spectral metrics for a 1D signal.

    Line-by-line design for live defense:
    1. Convert input to a 1D float64 NumPy array.
    2. Guard short (< 2 samples) or constant signals (zero variance).
    3. Subtract the DC mean so the 0 Hz offset does not dominate the spectrum.
    4. Compute the real-input FFT (`rfft`) and corresponding frequency bins (`rfftfreq`).
    5. Convert complex amplitudes to normalized power spectral density.
    6. Extract dominant frequency, peak power, spectral entropy, and high-frequency ratio.
    """
    # Step 1: Ensure we have a clean 1D float64 array.
    arr = np.asarray(signal, dtype=np.float64).ravel()
    n = arr.size

    # Step 2: A signal with fewer than 2 samples cannot resolve any oscillation.
    if n < 2:
        return FFTResult(
            dominant_frequency=0.0,
            peak_power=0.0,
            spectral_entropy=0.0,
            high_freq_ratio=0.0,
            top_frequencies=[],
        )

    # Step 3: Remove the DC (0 Hz) mean so steady sensor levels do not mask oscillations.
    centered = arr - np.mean(arr)

    # If the centered signal is flat (zero variance), return zeroed spectral features.
    if np.allclose(centered, 0.0, atol=1e-12):
        return FFTResult(
            dominant_frequency=0.0,
            peak_power=0.0,
            spectral_entropy=0.0,
            high_freq_ratio=0.0,
            top_frequencies=[],
        )

    # Step 4: Compute the real-valued Fast Fourier Transform and positive frequency bins.
    # `rfft` returns N//2 + 1 complex coefficients from 0 Hz up to Nyquist (sample_rate / 2).
    fft_coeffs = rfft(centered)
    freqs = rfftfreq(n, d=1.0 / sample_rate)

    # Step 5: Compute power spectrum (squared magnitude normalized by sample count).
    power = (np.abs(fft_coeffs) ** 2) / n

    # Exclude the 0 Hz DC bin (index 0) when searching for oscillatory peaks.
    ac_freqs = freqs[1:]
    ac_power = power[1:]
    if ac_power.size == 0 or float(np.sum(ac_power)) <= 1e-12:
        return FFTResult(
            dominant_frequency=0.0,
            peak_power=0.0,
            spectral_entropy=0.0,
            high_freq_ratio=0.0,
            top_frequencies=[],
        )

    # Step 6a: Dominant frequency and peak power correspond to the strongest AC bin.
    peak_idx = int(np.argmax(ac_power))
    dominant_freq = float(ac_freqs[peak_idx])
    peak_power = float(ac_power[peak_idx])

    # Step 6b: Normalize AC power into a probability distribution for spectral entropy.
    total_ac_power = float(np.sum(ac_power))
    prob = ac_power / total_ac_power
    nonzero = prob[prob > 0]
    entropy = float(-np.sum(nonzero * np.log2(nonzero)))
    max_entropy = float(np.log2(ac_power.size)) if ac_power.size > 1 else 1.0
    normalized_entropy = entropy / max_entropy if max_entropy > 0 else 0.0

    # Step 6c: High-frequency ratio = fraction of power above half the Nyquist frequency.
    nyquist = sample_rate / 2.0
    high_mask = ac_freqs >= (0.5 * nyquist)
    high_freq_ratio = float(np.sum(ac_power[high_mask]) / total_ac_power)

    # Step 6d: Top 3 frequencies sorted by descending spectral power.
    top_indices = np.argsort(ac_power)[::-1][:3]
    top_freqs = [float(ac_freqs[i]) for i in top_indices]

    return FFTResult(
        dominant_frequency=dominant_freq,
        peak_power=peak_power,
        spectral_entropy=float(normalized_entropy),
        high_freq_ratio=high_freq_ratio,
        top_frequencies=top_freqs,
    )
