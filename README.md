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
| Remaining-life error, NASA FD002 (259 unseen test engines) | **RMSE 16.6 cycles** (predict-the-mean: 42.9; previous version: 60.6) |
| Engine health check, operating states ignored | 0% of near-failure readings caught |
| Engine health check, one baseline per state | 59% of near-failure readings caught, 0% of healthy readings flagged |
| Bearings, baseline from one load only | 76% of healthy windows wrongly flagged |
| Bearings, one baseline per load | 2.5% healthy flagged, 100% of faulty windows caught |
| Method chosen | engines → **z-score** (periodicity 0.10 to 0.15); bearings → **FFT** (periodicity 0.70) |
| Actions vs NASA's true RUL | 46 truly critical engines, **0 missed** (27 grounded, rest to the shop) |

## How it fits together

```
n8n (daily or "run now")  --POST /run-->  api.py  -->  run_pipeline.py
   1 Sensor Profiler      states (k-Means + silhouette), periodicity      -> 01_sensor_profiler.md
   2 Method Selector      Jev-style "is it periodic?" + code rule         -> 02_method_selector.md
   3 Prognostics Analyst  engines: KNIME results; bearings: SciPy FFT     -> 03_prognostics_analyst.md
   4 Maintenance Planner  Jev-style action per unit + safety guard       -> 04_maintenance_planner.md
                          --POST work orders--> n8n: work-order file + Telegram alert
KNIME (turbofan_health_rul.knwf): states -> per-state z-scores -> health index -> Random Forest RUL -> CSVs
```

Each agent follows the same pattern: tested Python tools compute the evidence → a Jev-style
decision model proposes a decision with probabilities → a code guard accepts, overrides
(safety) or escalates to a person → a crewAI LLM agent reviews and can flag units for a person.

## Repository map

| Folder / file | What is in it |
|---|---|
| `config.py` | every threshold and path, with the reason for each |
| `engine/` | analysis tools: loaders, profiling, method rule, states, z-scores, FFT, bearing branch |
| `knime/` | `turbofan_health_rul.knwf` (the KNIME workflow) |
| `knime_outputs/` | CSVs exported by KNIME, read by the agents |
| `reference_python/` | Python copy of the KNIME workflow, used to verify it |
| `decision/` | Jev-style decision client and the guard rules |
| `agents/` | the four agents, the LLM reviewer and the run folder writer |
| `automation/` | the two n8n workflows |
| `run_pipeline.py`, `api.py` | run once from the command line, or from n8n over HTTP |
| `runs/` | one folder per run (md files, charts, decisions.json) |
| `results/` | numbers quoted in the report, the KNIME parity check, a sample run |
| `docs/` | KNIME build guide, FFT line by line, viva notes, setup guide, Superpowers design/plan/review |
| `tests/` | 37 automated tests |

## Run it

Full step-by-step instructions: [`docs/SETUP_GUIDE.md`](docs/SETUP_GUIDE.md).

```bash
docker compose up -d --build                      # our own Ollama (11435), n8n (5680), API (8765)
docker exec turbofan-ollama ollama pull tev1       # Jev-style decision model
docker exec turbofan-ollama ollama pull qwen2.5:3b # chat model for the crewAI agents
docker exec turbofan-api python run_pipeline.py    # one full run -> runs/<timestamp>/
docker exec turbofan-api python -m pytest -q       # tests
```

Without Docker: `pip install -r requirements.txt`, then `python run_pipeline.py --offline`
(rules decide, nothing is sent) or a full run with Ollama and n8n running.

## Data

- NASA C-MAPSS turbofan engine degradation simulation, FD001 and FD002 (in `data/raw/` and `data/csv/`).
- Case Western Reserve University bearing data, 48 kHz drive end, 28 recordings cut into
  4,096-sample windows (`data/bearing/cwru_windows.npz`, built by `tools/prepare_bearing_data.py`).

## Credits

Started from Aman Malhi's first version (commit history preserved); redesigned and
extended by the team. Built with the Superpowers workflow (design → plan → tests first →
review), with documents in `docs/superpowers/`.
