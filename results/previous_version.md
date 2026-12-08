# Previous version (commit 057ecea), measured by tools/measure_previous_version.py

Offline mode of the first pipeline (its rule-based stand-in for the LLM), every engine.

| Dataset | Test engines | RUL RMSE (uncapped truth) | RUL RMSE (capped truth) | Test engines labelled degraded | Train engines' first 40 cycles labelled degraded | FFT "dominant frequency" = lowest bin | Train engines its prompt rule calls "condition_shift" |
|---|---|---|---|---|---|---|---|
| FD001 | 100 | 60.6 | 59.0 | 100/100 | 100/100 | 62/100 | 0/100 |
| FD002 | 259 | 54.7 | 46.7 | 98/259 | 102/260 | 6/259 | 260/260 |
