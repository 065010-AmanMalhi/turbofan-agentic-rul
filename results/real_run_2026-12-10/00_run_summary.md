# Run summary

*Run `2026-12-10_15-15-38` · written 2026-12-10 16:47:42*

- Mode: **full**; decision model `tev1` at http://127.0.0.1:11435
- Methods chosen: turbofan_FD002 -> **zscore**, turbofan_FD001 -> **zscore**, bearing_CWRU -> **fft**
- FD002 remaining-life error (RMSE, capped): **16.6 cycles** on 259 test engines
- Truly critical engines (true RUL <= 15): 46; grounded: 24; missed: 0
- Faulty bearings actioned: 24 of 24; healthy bearings actioned: 0
- n8n: sent: {"status":"accepted","work_orders_filed":167,"file":"/files/work_orders_2026-12-10_15-15-38.md"}
- LLM reviews: Profiler: llm, Selector: llm, Analyst: llm, Planner: llm
- Reviewers who disagreed (a person should read their md): Profiler (The turbofan_FD002 and turbofan_FD001 streams have significantly different operating states and sampling frequencies, which could lead to inconsistent); Analyst (The analysis of turbofan_FD001 shows a high near-failure reading flag rate (90%) with states ignored, indicating a significant number of units are fla); Planner (Units turbofan_FD002 u91, u98, u99, u103, and u104 have final actions that do not align with their health index trends. Specifically, u91 and u98 have)
- Duration: 5523 s

Files: 01_sensor_profiler.md, 02_method_selector.md, 03_prognostics_analyst.md,
04_maintenance_planner.md, decisions.json, charts (*.png).
