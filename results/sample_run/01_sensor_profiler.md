# Agent 1 - Sensor Profiler

*Run `2026-12-08_23-39-34` · written 2026-12-08 23:39:36*

## What was measured

| Stream | Sampling | Units | Rows / windows | Samples per series | Operating states | Periodicity (median) |
|---|---|---|---|---|---|---|
| turbofan_FD002 | 1 reading per flight cycle | 260 | 53,759 | 199 | 6 | 0.15 (max 0.29) |
| turbofan_FD001 | 1 reading per flight cycle | 100 | 20,631 | 199 | 1 | 0.10 (max 0.35) |
| bearing_CWRU | 48,000 samples per second | 28 | 520 | 4,096 | 4 | 0.70 (max 0.91) |

Periodicity = best autocorrelation after removing the trend (0 = never repeats, 1 = repeats perfectly).

## Operating states

- **turbofan_FD002**: 6 operating state(s), found by k-Means on 3 operating settings, k chosen by silhouette. k-Means states agree with the KNIME rule `state = round(op_setting_1)` on 100.0% of rows.
- **turbofan_FD001**: 1 operating state(s), found by k-Means on 3 operating settings, k chosen by silhouette.
- **bearing_CWRU**: 4 operating state(s), found by motor load recorded with each file (0-3 hp).

Different operating states are different kinds of normal, not faults. Every later step
compares a reading only with healthy readings from the same state.

## Reviewer (offline)

LLM review not run (LLM reviews switched off for this run).
