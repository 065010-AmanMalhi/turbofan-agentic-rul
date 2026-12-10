# Agent 1 - Sensor Profiler

*Run `2026-12-10_15-15-38` · written 2026-12-10 15:17:05*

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

## Reviewer (llm)

The turbofan_FD002 and turbofan_FD001 streams have significantly different operating states and sampling frequencies, which could lead to inconsistent data interpretation. Turbofan_FD002 has 6 operating states and 260 units, while turbofan_FD001 has 1 operating state and 100 units. Additionally, turbofan_FD002 has a longer sampling interval (median 0.15) compared to turbofan_FD001 (median 0.10), which could affect the reliability of the data. These differences require human review to ensure accurate analysis.
