# Agent 3 - Prognostics Analyst

*Run `2026-12-10_15-15-38` · written 2026-12-10 15:20:20*

## turbofan_FD002 (z-score branch)

Source of the model results: **Python reference of the KNIME workflow (KNIME exports not found)**.

**Remaining useful life on NASA's 259 test engines**

| Measure | Value |
|---|---|
| RMSE (true RUL capped at 125, standard practice) | **16.6 cycles** |
| MAE (capped) | 12.5 cycles |
| RMSE against uncapped truth | 28.3 cycles |
| Baseline: predict the average training label for every engine | 44.9 cycles |

**Why operating states matter (training engines, flag = health index > 3)**

| Baseline | Healthy readings flagged (cycles 31-60) | Readings flagged in the last 10 cycles before failure |
|---|---|---|
| One baseline, states ignored | 0.0% | 0.0% |
| One baseline per operating state | 0.0% | 59.0% |

**Fleet health:** 30 critical, 95 degrading,
134 healthy.

**10 engines with the least remaining life**

| unit_number | state | health_index | hi_trend | rul | true_rul |
|---|---|---|---|---|---|
| 210 | 42 | 4.53 | 0.06 | 1.9 | 8 |
| 134 | 42 | 5.65 | 0.11 | 4.22 | 9 |
| 186 | 20 | 2.89 | 0.05 | 4.34 | 10 |
| 64 | 42 | 2.48 | -0.03 | 4.82 | 14 |
| 138 | 42 | 2.68 | 0.02 | 4.96 | 7 |
| 252 | 20 | 3.24 | -0.0 | 6.14 | 12 |
| 11 | 0 | 3.29 | 0.12 | 6.89 | 6 |
| 102 | 42 | 2.56 | 0.07 | 7.63 | 8 |
| 227 | 42 | 2.4 | -0.01 | 7.9 | 14 |
| 103 | 10 | 3.48 | 0.01 | 8.92 | 8 |

![health and RUL](fd002_health_and_rul.png)


## turbofan_FD001 (z-score branch)

Source of the model results: **Python reference of the KNIME workflow (KNIME exports not found)**.

**Remaining useful life on NASA's 100 test engines**

| Measure | Value |
|---|---|
| RMSE (true RUL capped at 125, standard practice) | **16.5 cycles** |
| MAE (capped) | 12.1 cycles |
| RMSE against uncapped truth | 17.7 cycles |
| Baseline: predict the average training label for every engine | 41.9 cycles |

**Why operating states matter (training engines, flag = health index > 3)**

| Baseline | Healthy readings flagged (cycles 31-60) | Readings flagged in the last 10 cycles before failure |
|---|---|---|
| One baseline, states ignored | 0.0% | 90.5% |
| One baseline per operating state | 0.0% | 90.5% |

**Fleet health:** 6 critical, 43 degrading,
51 healthy.

**10 engines with the least remaining life**

| unit_number | state | health_index | hi_trend | rul | true_rul |
|---|---|---|---|---|---|
| 34 | 0 | 3.52 | 0.13 | 6.86 | 7 |
| 81 | 0 | 3.2 | 0.07 | 7.64 | 8 |
| 35 | 0 | 3.22 | 0.07 | 8.35 | 11 |
| 82 | 0 | 3.09 | 0.1 | 9.02 | 9 |
| 56 | 0 | 3.01 | 0.03 | 14.12 | 15 |
| 76 | 0 | 3.48 | 0.08 | 14.82 | 10 |
| 66 | 0 | 3.29 | 0.07 | 15.34 | 14 |
| 68 | 0 | 2.97 | 0.07 | 16.7 | 8 |
| 49 | 0 | 2.87 | 0.02 | 17.06 | 21 |
| 100 | 0 | 3.32 | 0.09 | 17.23 | 20 |

![health and RUL](fd001_health_and_rul.png)


## bearing_CWRU (FFT branch)

Source: **engine/bearing_analysis.py (SciPy FFT)**. Each 4,096-sample window was turned into FFT features
(share of energy in 2-6 kHz, spectral centroid, RMS) and compared with healthy windows
recorded at the same motor load. Only held-out windows are scored.

| Baseline | Healthy windows flagged | Faulty windows flagged |
|---|---|---|
| One baseline (load 0 only), states ignored | 76.2% | 100.0% |
| One baseline per load state | 2.5% | 100.0% |

Recordings classified correctly (healthy vs not healthy): **28 of 28**.

| file | label | load | rpm | windows | flagged_share | health_state |
|---|---|---|---|---|---|---|
| B007_0 | ball | 0 | 1797 | 15 | 1.0 | faulty |
| B007_1 | ball | 1 | 1772 | 15 | 1.0 | faulty |
| B007_2 | ball | 2 | 1750 | 15 | 1.0 | faulty |
| B007_3 | ball | 3 | 1730 | 15 | 1.0 | faulty |
| B014_0 | ball | 0 | 1797 | 15 | 1.0 | faulty |
| B014_1 | ball | 1 | 1772 | 15 | 1.0 | faulty |
| B014_2 | ball | 2 | 1750 | 15 | 1.0 | faulty |
| B014_3 | ball | 3 | 1730 | 15 | 1.0 | faulty |
| B021_0 | ball | 0 | 1797 | 15 | 1.0 | faulty |
| B021_1 | ball | 1 | 1772 | 15 | 1.0 | faulty |
| B021_2 | ball | 2 | 1750 | 15 | 1.0 | faulty |
| B021_3 | ball | 3 | 1730 | 15 | 1.0 | faulty |
| IR007_0 | inner_race | 0 | 1797 | 15 | 1.0 | faulty |
| IR007_1 | inner_race | 1 | 1772 | 15 | 1.0 | faulty |
| IR007_2 | inner_race | 2 | 1750 | 15 | 1.0 | faulty |
| IR007_3 | inner_race | 3 | 1730 | 15 | 1.0 | faulty |
| IR014_0 | inner_race | 0 | 1797 | 15 | 1.0 | faulty |
| IR014_1 | inner_race | 1 | 1772 | 15 | 1.0 | faulty |
| IR014_2 | inner_race | 2 | 1750 | 15 | 1.0 | faulty |
| IR014_3 | inner_race | 3 | 1730 | 15 | 1.0 | faulty |
| IR021_0 | inner_race | 0 | 1797 | 15 | 1.0 | faulty |
| IR021_1 | inner_race | 1 | 1772 | 15 | 1.0 | faulty |
| IR021_2 | inner_race | 2 | 1750 | 15 | 1.0 | faulty |
| IR021_3 | inner_race | 3 | 1730 | 15 | 1.0 | faulty |
| Normal_0 | normal | 0 | 1797 | 20 | 0.05 | healthy |
| Normal_1 | normal | 1 | 1772 | 20 | 0.0 | healthy |
| Normal_2 | normal | 2 | 1750 | 20 | 0.0 | healthy |
| Normal_3 | normal | 3 | 1730 | 20 | 0.05 | healthy |

![bearing FFT by load](bearing_fft_by_load.png)

## Reviewer (llm)

The analysis of turbofan_FD001 shows a high near-failure reading flag rate (90%) with states ignored, indicating a significant number of units are flagged as potentially near-failure. This is higher than the 59% near-failure flag rate for turbofan_FD002, suggesting a need for human review to ensure these units are not flagged unnecessarily. Turbofan_FD001 also has a higher number of critical states (6 vs 3 for turbofan_FD002), which could be a sign of a more critical condition that requires human oversight.
