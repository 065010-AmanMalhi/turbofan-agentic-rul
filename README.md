# State-Aware Agentic Health Monitoring for Turbofan Engines

Group project, Fraud Analytics and Anomaly Detection (Prof. Ashok Kumar Harnal), FORE School of Management.
**Team:** Akshit Kansal, Aman Malhi, Mayank.

An agentic system that examines sensor data, decides how to analyse it (z-score or FFT),
has a modelling engine carry out the analysis, predicts remaining useful life, decides a
maintenance action for every unit, and acts on it through n8n. Every agent writes its
reasoning to a Markdown file in a timestamped run folder.

The core idea, taken from the brief: **two streams can both be normal and simply reflect
different operating states.** The system finds the operating state first and judges every
reading only against healthy readings from the same state.

## Results (from `results/` and the run folders)

| What | Result |
|---|---|
| Remaining-life error, NASA FD002 (259 unseen test engines) | **RMSE 16.6 cycles** (predict-the-training-mean: 44.9; previous version: 46.7) |
| Remaining-life error, NASA FD001 (100 unseen test engines) | **RMSE 16.5 cycles** (predict-the-training-mean: 41.9; previous version: 59.0) |
| Engine health check, operating states ignored | 0% of near-failure readings caught |
| Engine health check, one baseline per state | 59% of near-failure readings caught, 0% of healthy readings flagged |
| Bearings, baseline from one load only | 76% of healthy windows wrongly flagged |
| Bearings, one baseline per load | 2.5% healthy flagged, 100% of faulty windows caught |
| Method chosen | engines → **z-score** (stream median periodicity 0.10 to 0.15); bearings → **FFT** (median 0.70) |
| Actions vs NASA's true RUL (rule mode) | 46 truly critical engines, **0 missed** (27 grounded, rest to the shop) |

## Results at a glance

| | |
|---|---|
| Remaining-life error (FD002, 259 unseen engines) | **16.6 cycles RMSE** (naive baseline 44.9, previous version 46.7) |
| Engines within 15 cycles of failure left without action (real run) | **0 of 46** (the decision model alone would have left 2) |
| Early warning (watch level) | **all 260 engines, median 47 cycles before failure**, no alarm in early life |
| Effect of modelling operating states | engines: near-failure flagged 0% → 59%; bearings: false alarms 76% → 2.5% |
| Real run on the college PC | 287 units decided by `tev1`, 25 changed by the guard, 167 work orders filed by n8n |

- **Report:** [`report/Turbofan_Agentic_Health_Monitoring_Report.pdf`](report/Turbofan_Agentic_Health_Monitoring_Report.pdf) (15 figures)
- **Interactive dashboard of the real run:** [`results/real_run_2026-12-10/dashboard.html`](results/real_run_2026-12-10/dashboard.html) (download and open in a browser)
- **Rebuild figures / dashboard / PDF:** `python tools/make_report_figures.py`, `python tools/build_dashboard.py`, `python tools/build_report.py`

## How it fits together

```
n8n (daily or "run now")  --POST /run-->  api.py  -->  run_pipeline.py
   1 Sensor Profiler      states (k-Means + silhouette), periodicity      -> 01_sensor_profiler.md
   2 Method Selector      Jev-style "is it periodic?" + code rule         -> 02_method_selector.md
   3 Prognostics Analyst  engines: scikit-learn engine; bearings: SciPy FFT -> 03_prognostics_analyst.md
   4 Maintenance Planner  Jev-style action per unit + safety guard       -> 04_maintenance_planner.md
                          --POST work orders--> n8n: work-order file (+ optional Telegram alert)
Engine: states -> per-state z-scores -> health index -> Random Forest RUL (KNIME version: docs/KNIME_BUILD_GUIDE.md)
```

What each agent does with its decision:

| Agent | Decides | How |
|---|---|---|
| Sensor Profiler | number of operating states | k-Means + silhouette (tool); LLM reviewer comments |
| Method Selector | z-score or FFT | decision model asks "is it periodic?" (recorded, advisory); the code rule is binding; LLM reviewer comments |
| Prognostics Analyst | health state, remaining life | engine / FFT results + fixed thresholds; LLM reviewer comments |
| Maintenance Planner | action per unit | decision model proposes (binding unless the guard objects) → safety guard → LLM reviewer can send units to a person → n8n acts |

Any reviewer who disagrees is listed in `00_run_summary.md`.

## Repository map

| Folder / file | What is in it |
|---|---|
| `config.py` | every threshold and path, with the reason for each |
| `engine/` | analysis tools: loaders, profiling, method rule, states, z-scores, FFT, bearing branch |
| `reference_python/` | the modelling engine (scikit-learn): states, per-state z-scores, health index, Random Forest RUL |
| `knime_outputs/` | where a KNIME build of the same engine would export its CSVs (used only if the parity check passes) |
| `decision/` | Jev-style decision client and the guard rules |
| `agents/` | the four agents, the LLM reviewer and the run folder writer |
| `automation/` | the two n8n workflows |
| `run_pipeline.py`, `api.py` | run once from the command line, or from n8n over HTTP |
| `runs/` | one folder per run (md files, charts, decisions.json) |
| `results/` | numbers quoted in the report; `real_run_2026-12-10/` = the submitted full run on the college PC; `sample_run/` = an offline run |
| `docs/` | KNIME build guide, FFT line by line, viva notes, setup guide, Superpowers design/plan/review |
| `tests/` | 43 automated tests |

## Run it

Full step-by-step instructions: [`docs/SETUP_GUIDE.md`](docs/SETUP_GUIDE.md).

**Shared college PC (Windows + Ubuntu/WSL, how the submitted run was made):**

```
copy college_pc.env .env
tools\setup_python.cmd                  # Python packages in .venv inside the folder
tools\start_ollama.cmd                  # our own portable Ollama on 11435, low priority
tools\ollama.cmd pull tev1              # Jev-style decision model
tools\ollama.cmd pull qwen2.5:3b        # chat model for the crewAI agents
(Ubuntu) docker compose up -d n8n       # our n8n on 5680, from the image already on the PC
.venv\Scripts\python run_pipeline.py    # one full run -> runs\<timestamp>\
```

**Machine with internet, everything in Docker:** `docker compose --profile full up -d --build`.

**Quick check without models:** `python run_pipeline.py --offline` (rules decide, nothing is sent).

## Data

- NASA C-MAPSS turbofan engine degradation simulation, FD001 and FD002 (in `data/raw/` and `data/csv/`).
- Case Western Reserve University bearing data, 48 kHz drive end, 28 recordings cut into
  4,096-sample windows (`data/bearing/cwru_windows.npz`, built by `tools/prepare_bearing_data.py`).

## Credits

Started from Aman Malhi's first version (commit history preserved); redesigned and
extended by the team. Built with the Superpowers workflow (design → plan → tests →
review), with documents in `docs/superpowers/`.
