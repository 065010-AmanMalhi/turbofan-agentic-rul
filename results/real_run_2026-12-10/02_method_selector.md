# Agent 2 - Method Selector

*Run `2026-12-10_15-15-38` · written 2026-12-10 15:19:24*

## Decision

| Stream | Method | Model: P(periodic) | Model vs rule | Reason (code guard) |
|---|---|---|---|---|
| turbofan_FD002 | **zscore** | 0.76 | model disagreed; code guard rule applied | periodicity 0.15 < 0.25: the signal does not repeat; it drifts, so deviation from its normal level is the information (z-score). |
| turbofan_FD001 | **zscore** | 0.71 | model disagreed; code guard rule applied | periodicity 0.10 < 0.25: the signal does not repeat; it drifts, so deviation from its normal level is the information (z-score). |
| bearing_CWRU | **fft** | 0.82 | model and rule agree | periodicity 0.70 >= 0.25 and 4096 samples >= 256: the signal repeats, so its frequencies carry the information (FFT). |

Decision model: decision model used.

## Why this matters

- FFT describes a signal by the frequencies it repeats at. That only means something for a
  signal that repeats, such as a bearing vibrating thousands of times a second.
- A turbofan sensor logged once per flight does not repeat; it drifts as the engine wears.
  An FFT of it shows only the trend. The right question is "how far is this reading from
  normal for this operating state?", which is a z-score.

## Reviewer (llm)

All units have been correctly assigned the appropriate method based on their periodicity and sample size. turbofan_FD002 and turbofan_FD001 both have periodicity less than 0.25, indicating they drift over time, thus z-score is the correct choice. bearing_CWRU has periodicity greater than or equal to 0.25 and sample size greater than 256, indicating it repeats, hence FFT is the correct choice.
