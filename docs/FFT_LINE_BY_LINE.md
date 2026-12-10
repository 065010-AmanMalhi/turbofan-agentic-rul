# The FFT code, line by line (`engine/fft.py`)

The brief allows SciPy in place of KNIME for the FFT, provided the FFT code is explained
line by line. This document does that.

## The idea first

A vibration sensor on a motor records 48,000 numbers per second. Plotted, they look like
noise. The Fast Fourier Transform (FFT) answers one question about them: **how much of
each frequency is inside this signal?**

- A **healthy** bearing mostly hums at low frequencies linked to the shaft turning.
- A **damaged** bearing has a pit or crack. Every time a ball rolls over it there is a tiny
  impact, and each impact makes the metal housing ring at high frequencies (thousands of Hz).

So "what share of the energy is at high frequency?" separates healthy from damaged, and
the FFT is how that is measured.

A window is 4,096 samples (4,096 / 48,000 = 85 milliseconds). The FFT of 4,096 samples
gives 2,049 frequency bins, 0 Hz to 24,000 Hz, each 48,000 / 4,096 = **11.7 Hz** wide.

## The code

```python
def fft_features(window, fs: float) -> dict:
```
Takes one window of samples and the sampling rate `fs` (48,000 samples per second).

```python
    x = np.asarray(window, dtype=float)              # 1
```
**1.** Make sure the samples are a NumPy array of decimal numbers, so the maths below works
on the whole array at once.

```python
    n = x.size                                        # 2
```
**2.** `n` = number of samples (4,096). Both the frequency spacing and the scaling depend on it.

```python
    x = x - x.mean()                                  # 3
```
**3.** Subtract the average. A sensor can sit at a constant offset (for example +0.01 g).
That offset is "0 Hz" energy and would dominate the spectrum while saying nothing about vibration.

```python
    rms = float(np.sqrt(np.mean(x ** 2)))             # 4
```
**4.** Root-mean-square: square every sample, average, take the square root. One number for
"how strong is the vibration overall" (in g). Kept as context next to the FFT features.

```python
    spectrum = rfft(x)                                # 5
```
**5.** The FFT itself. `rfft` is the version for real-valued input (a sensor gives real
numbers). It returns `n/2 + 1` = 2,049 complex numbers, one per frequency from 0 Hz up to
half the sampling rate (24 kHz, the Nyquist limit: the highest frequency that 48,000
samples per second can capture). Each complex number holds how much of that frequency
is present (its size) and its timing (its angle).

```python
    freqs = rfftfreq(n, d=1.0 / fs)                   # 6
```
**6.** The frequency in Hz that each of the 2,049 numbers belongs to: 0, 11.7, 23.4, ...,
24,000. `d` is the time between samples (1/48,000 s).

```python
    power = np.abs(spectrum) ** 2 / n                 # 7
```
**7.** Energy at each frequency. `np.abs` gives the size of each complex number (the timing
is not needed). Squaring turns amplitude into power, and dividing by `n` keeps windows of
different lengths comparable.

```python
    power[0] = 0.0                                    # 8
```
**8.** Bin 0 is 0 Hz, the constant part. It was removed in step 3; this sets it exactly to zero.

```python
    total = power.sum()                               # 9
```
**9.** Total energy in the window, used to turn energies into shares.

```python
    if total <= 0:                                    # 10
        return {...zeros...}
```
**10.** A completely flat window (sensor disconnected) has no spectrum. Return zeros instead
of dividing by zero.

```python
    dominant = float(freqs[np.argmax(power)])         # 11
```
**11.** `np.argmax` finds the bin with the most energy; `freqs[...]` turns it into Hz.
This is the frequency the bearing "sings" at most strongly.

```python
    centroid = float((freqs * power).sum() / total)   # 12
```
**12.** Spectral centroid: the energy-weighted average frequency, the spectrum's "centre of
mass". If energy moves to higher frequencies, the centroid moves up.

```python
    low, high = BEARING_HF_BAND                       # 13
```
**13.** The band 2,000 to 6,000 Hz (set in `config.py`), where impacts from a damaged bearing
make the housing ring.

```python
    in_band = (freqs >= low) & (freqs < high)         # 14
```
**14.** A True/False mask marking which of the 2,049 bins fall inside that band.

```python
    hf_ratio = float(power[in_band].sum() / total)    # 15
```
**15.** Share of all energy that sits in the band, a number from 0 to 1. Measured on the
CWRU data: healthy bearings 0.38 to 0.70 depending on load, damaged bearings about 0.87.

```python
    return {"rms_g": rms, "dominant_freq_hz": dominant,
            "spectral_centroid_hz": centroid, "hf_band_ratio": hf_ratio}
```
The four features for this window.

## What happens next (engine/bearing_analysis.py)

The FFT features are not judged on their own. A healthy bearing's high-frequency share is
0.70 at 0 hp load but about 0.40 at 1 to 3 hp. Those are **different operating states, not
faults**. So each window's features are z-scored against healthy windows **recorded at the
same load**:

- one baseline per load: 2.5% of unseen healthy windows flagged, 100% of faulty windows flagged
- one baseline from load 0 only: **76%** of healthy windows wrongly flagged

## Why FFT for the bearings and not for the engines

The Method Selector measured how strongly each signal repeats (periodicity: best
autocorrelation after removing the trend):

- bearing vibration: median **0.70**. It repeats, so frequency content is meaningful → FFT.
- turbofan sensors: stream median **0.10 to 0.15** (single series up to 0.35). One reading per flight, slowly drifting with wear.
  An FFT of such a series puts most energy in the lowest bins (the trend itself): in the
  first version of the pipeline the "dominant frequency" of FD001 test engines was the
  lowest bin for 62 of 100 engines (`results/previous_version.md`).
  → z-score against the healthy level of the same operating state.

The rule (`engine/strategy.py`): FFT if periodicity ≥ 0.25 and the window has ≥ 256 samples.
