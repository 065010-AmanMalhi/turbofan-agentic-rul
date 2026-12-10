# Run summary

*Run `2026-12-08_23-39-34` · written 2026-12-08 23:39:53*

- Mode: **offline (rules only, nothing sent)**; decision model `tev1` at http://localhost:11435
- Methods chosen: turbofan_FD002 -> **zscore**, turbofan_FD001 -> **zscore**, bearing_CWRU -> **fft**
- FD002 remaining-life error (RMSE, capped): **16.6 cycles** on 259 test engines
- Truly critical engines (true RUL <= 15): 46; grounded: 27; missed: 0
- Faulty bearings actioned: 24 of 24; healthy bearings actioned: 0
- n8n: not sent (--offline)
- LLM reviews: Profiler: offline, Selector: offline, Analyst: offline, Planner: offline
- Reviewers who disagreed (a person should read their md): none
- Duration: 19 s

Files: 01_sensor_profiler.md, 02_method_selector.md, 03_prognostics_analyst.md,
04_maintenance_planner.md, decisions.json, charts (*.png).
