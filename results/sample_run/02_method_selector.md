# Agent 2 - Method Selector

*Run `2026-12-08_23-39-34` · written 2026-12-08 23:39:36*

## Decision

| Stream | Method | Model: P(periodic) | Model vs rule | Reason (code guard) |
|---|---|---|---|---|
| turbofan_FD002 | **zscore** | - | no model answer | periodicity 0.15 < 0.25: the signal does not repeat; it drifts, so deviation from its normal level is the information (z-score). |
| turbofan_FD001 | **zscore** | - | no model answer | periodicity 0.10 < 0.25: the signal does not repeat; it drifts, so deviation from its normal level is the information (z-score). |
| bearing_CWRU | **fft** | - | no model answer | periodicity 0.70 >= 0.25 and 4096 samples >= 256: the signal repeats, so its frequencies carry the information (FFT). |

Decision model: decision model not used (--offline); rule decided alone.

## Why this matters

- FFT describes a signal by the frequencies it repeats at. That only means something for a
  signal that repeats, such as a bearing vibrating thousands of times a second.
- A turbofan sensor logged once per flight does not repeat; it drifts as the engine wears.
  An FFT of it shows only the trend. The right question is "how far is this reading from
  normal for this operating state?", which is a z-score.

## Reviewer (offline)

LLM review not run (LLM reviews switched off for this run).
