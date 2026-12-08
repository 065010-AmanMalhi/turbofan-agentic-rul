"""
engine/profiling.py
-------------------
Measurements the Sensor Profiler agent uses to describe a data stream before anyone
decides how to analyse it.

Functions
- periodicity_score(x)        -> float in [0, 1]: how strongly the signal repeats itself
- count_operating_states(ops) -> int: how many distinct operating conditions the data has

Why periodicity decides z-score vs FFT
An FFT breaks a signal into the frequencies it repeats at. That only means something
if the signal actually repeats (vibration, sound, a rotating shaft). A turbofan sensor
logged once per flight does not repeat; it drifts slowly as the engine wears. So we
measure "does it repeat?" first, and only then choose the method.
"""

import numpy as np
import pandas as pd
from scipy.signal import detrend
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from config import RANDOM_SEED


def periodicity_score(x) -> float:
    """Best autocorrelation after removing the trend (0 = no repetition, 1 = perfect repetition).

    Steps
    1. Remove the straight-line trend, so slow wear does not look like a pattern.
    2. Autocorrelation: compare the signal with a shifted copy of itself, for every shift.
       A signal that repeats every P samples matches itself again at shift P.
    3. Skip the first "hump" near shift 0 (every signal matches itself when barely shifted):
       start looking after the autocorrelation first goes negative.
    4. Return the highest match found after that point.
    """
    x = np.asarray(x, dtype=float)
    if x.size < 4:
        return 0.0
    x = detrend(x)                     # step 1: remove the linear trend
    x = x - x.mean()
    if x.std() < 1e-12:                # flat signal: nothing can repeat
        return 0.0
    n = x.size
    # step 2: full autocorrelation, keep shifts 0..n-1, scale so shift 0 equals 1
    ac = np.correlate(x, x, mode="full")[n - 1:] / (x.var() * n)
    negative = np.flatnonzero(ac < 0)  # step 3: first shift where the match turns negative
    if negative.size == 0:
        return 0.0
    window = ac[negative[0]: n // 2]   # only shifts up to half the length are trustworthy
    return float(max(0.0, window.max())) if window.size else 0.0   # step 4


def count_operating_states(ops: pd.DataFrame, max_states: int = 8) -> int:
    """Count operating conditions from the operating-setting columns.

    - If the settings barely move (largest standard deviation < 0.5), there is one state.
    - Otherwise try k = 2..max_states clusters and keep the k whose clusters are the most
      clearly separated (highest silhouette score; 1.0 means perfectly separated groups).
    """
    if float(ops.std().max()) < 0.5:
        return 1
    scaled = StandardScaler().fit_transform(ops)
    # a random sample of 5,000 rows keeps the silhouette calculation fast
    rng = np.random.default_rng(RANDOM_SEED)
    sample = scaled[rng.choice(len(scaled), size=min(5000, len(scaled)), replace=False)]
    best_k, best_score = 1, -1.0
    for k in range(2, max_states + 1):
        labels = KMeans(n_clusters=k, n_init=10, random_state=RANDOM_SEED).fit_predict(sample)
        score = silhouette_score(sample, labels)
        if score > best_score + 1e-6:      # a bigger k must be strictly better to win
            best_k, best_score = k, score
    return best_k
