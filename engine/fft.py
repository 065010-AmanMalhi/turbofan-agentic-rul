"""
engine/fft.py
-------------
Fast Fourier Transform (FFT) features for one window of vibration. Explained line by
line in docs/FFT_LINE_BY_LINE.md.

The idea in one sentence: the FFT rewrites a wiggly signal as a list of "how much of
each frequency is in it". A healthy bearing hums at a few low frequencies; a damaged
bearing gets hit by a small impact every time a ball rolls over the damage, and those
impacts make the housing ring at high frequencies (thousands of Hz).

Function
- fft_features(window, fs) -> dict with
    rms_g                 overall vibration level (time domain, for context)
    dominant_freq_hz      the frequency with the most energy
    spectral_centroid_hz  the "centre of mass" of the spectrum (higher = more high-frequency energy)
    hf_band_ratio         share of energy between 2 kHz and 6 kHz (0..1)
"""

import numpy as np
from scipy.fft import rfft, rfftfreq

from config import BEARING_HF_BAND


def fft_features(window, fs: float) -> dict:
    x = np.asarray(window, dtype=float)              # 1. the samples as a float array
    n = x.size                                        # 2. number of samples (4096)
    x = x - x.mean()                                  # 3. remove the average (0 Hz offset)
    rms = float(np.sqrt(np.mean(x ** 2)))             # 4. root-mean-square level of vibration

    spectrum = rfft(x)                                # 5. FFT of a real signal: n/2 + 1 complex numbers
    freqs = rfftfreq(n, d=1.0 / fs)                   # 6. the frequency (Hz) each number belongs to
    power = np.abs(spectrum) ** 2 / n                 # 7. energy at each frequency = |complex number|^2

    power[0] = 0.0                                    # 8. ignore 0 Hz (already removed in step 3)
    total = power.sum()                               # 9. total energy in the window
    if total <= 0:                                    # 10. a silent window has no spectrum to read
        return {"rms_g": rms, "dominant_freq_hz": 0.0, "spectral_centroid_hz": 0.0, "hf_band_ratio": 0.0}

    dominant = float(freqs[np.argmax(power)])         # 11. frequency with the most energy
    centroid = float((freqs * power).sum() / total)   # 12. energy-weighted average frequency
    low, high = BEARING_HF_BAND                       # 13. the 2-6 kHz band where impacts ring
    in_band = (freqs >= low) & (freqs < high)         # 14. which frequency bins fall in that band
    hf_ratio = float(power[in_band].sum() / total)    # 15. share of all energy inside the band

    return {"rms_g": rms, "dominant_freq_hz": dominant,
            "spectral_centroid_hz": centroid, "hf_band_ratio": hf_ratio}
