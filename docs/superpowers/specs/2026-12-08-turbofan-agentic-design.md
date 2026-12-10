# Design: State-Aware Agentic Health Monitoring for Turbofan Engines

**Date:** 2026-12-08  
**Team:** Akshit Kansal, Aman Malhi, Mayank  
**Course:** Fraud Analytics and Anomaly Detection (Prof. Ashok Kumar Harnal)  
**Deadline:** 10 Dec 2026  
**Status:** Approved 2026-12-08. The team delegated all technical decisions to the builder; the calls made are listed in sections 5, 7 and 11.

---

## 1. Intent and the why

The brief asks for an agentic system that looks at sensor data, decides how to analyse
it (z-score or FFT), has a modelling engine carry out that analysis, and then decides
on and takes an action. The brief also stresses that two streams of sensor data can
both be normal and simply reflect different operating states of a machine.

This project uses jet engines as the main case. Engines fly in different operating
conditions, so sensor levels change with the condition and not only with wear. A system
that does not separate "different state" from "wearing out" either raises false alarms
or misses failing engines. The system first identifies the operating state, then measures
wear against that state's normal values, predicts the remaining useful life (RUL) in flight
cycles, and triggers maintenance actions.

A second, contrasting dataset (bearing vibration) is included so that the method decision
is shown for real: the same agent chooses z-score for the engine data and FFT for the
vibration data, and records the evidence for each choice.

## 2. Goals, non-goals, anti-goals

**Goals**
- G1. Identify operating states automatically and keep them separate from faults.
- G2. Choose z-score or FFT for each data stream from measured evidence, and log the reason.
- G3. Predict engine RUL with a trained model, scored against NASA's official answer key.
- G4. Turn each result into an action (log, monitor, schedule maintenance, ground engine)
  that n8n carries out for real.
- G5. Write each agent's output to its own `.md` file in a timestamped run folder.
- G6. Keep every module simple, commented and explainable line by line, including the FFT code.
- G7. Use KNIME as the real modelling engine for the engine data.

**Non-goals**
- Beating published RUL benchmarks with deep learning (LSTM/CNN). The aim is a sound,
  explainable model.
- A web dashboard. The md audit trail and n8n are the interface.
- Real-time streaming. Runs are batch, triggered by n8n or the command line.

**Anti-goals (failure even if it "works")**
- Agents that only narrate decisions already hard-coded in Python.
- Any z-score that ignores operating state.
- Numbers in the report that cannot be reproduced from the repo.
- Paid APIs, or anything that cannot run offline on a college PC and a student laptop.

## 3. Constraints

- KNIME is available only on college PCs (remote access). The workflow must use only
  KNIME's built-in nodes (no Python nodes or extensions) and must be exported as `.knwf`.
  The viva may run it on any college PC.
- The agent side runs on a Windows laptop with Docker Desktop and WSL2 (Ollama and n8n in
  Docker, Python 3.12 in a virtual environment). Everything must be free and local.
- The prof requires the Superpowers skills. Design, plan, tests and reviews are kept
  in `docs/superpowers/`.
- Teammate Aman Malhi's repo is the starting point and his commit history is preserved.

## 4. Evidence gathered before design

Aman's existing pipeline was run on every engine (offline mode):

| Check | Result |
|---|---|
| FD001 engines labelled "degraded" | 100 / 100, all `trigger_alert` |
| FD001 first 40 cycles only (healthy engines) | still 100 / 100 "degraded" |
| RUL error on NASA test set (RMSE) | 60.6 cycles (predicting the mean for all: 41.6) |
| FFT "dominant frequency" | the lowest bin (a trend, not a cycle) in 100 / 100 engines |
| FD002 under the prompt rule `op_setting_std >= 0.5` | all 260 engines "condition_shift", never an alert |

Prototypes for the new design:

| Check | Result |
|---|---|
| Periodicity score (best autocorrelation after detrending), turbofan engines | 0.03 to 0.17 |
| Periodicity score, bearing vibration windows | 0.29 and above |
| FD002 operating states found by k-Means (k = 6) on the 3 operating settings | 6 clean clusters |
| Engine health check with one global baseline (states ignored), FD002 | catches 0% of readings in the last 10 cycles before failure |
| Engine health check with a baseline per state, FD002 | catches 59% of those readings, 0% of healthy readings flagged |
| Bearing check with a baseline from load 0 only | flags 100% of healthy windows at loads 1 to 3 |
| Bearing check with a baseline per load state | 0% healthy flagged, 100% of faulty windows flagged |
| Random Forest RUL, FD002, per-state z-scores + 10-cycle mean + cycle | RMSE 16.5 (true RUL capped at 125) |
| Random Forest RUL, FD001, per-state z-scores | RMSE 17.2 (capped) |

Data trap found: CWRU `Normal_2.mat` holds two recordings (X098 and X099) and the load-1
recording comes first. The loader must pick the recording whose number matches the file.

## 5. Approaches considered

**A. Keep Aman's design, tune thresholds.** Cheapest. Rejected: the faults are structural
(per-engine 15-cycle baseline, states treated as a reason to stop looking, no trained
model, agents only narrate). Tuning cannot fix them.

**B. Everything in Python; KNIME only splits files.** Fast to build. Rejected: KNIME would
be decoration, and the brief names it as the modelling engine.

**C. (Chosen) KNIME does the engine modelling; Python does the FFT and the agents.**
KNIME finds the states, computes per-state z-scores and the health index, trains and
scores the RUL model, and exports CSVs. Python computes the bearing FFT (allowed by the
brief, with a line-by-line explanation) and a reference version of the KNIME logic used
only to verify KNIME's output. crewAI agents read the evidence, make the decisions and
trigger n8n. Chosen because it gives KNIME real weight, keeps the FFT explainable, and
works within the "KNIME only on college PCs" constraint (KNIME output CSVs are committed,
so the agent side runs anywhere).

## 6. Data

| Stream | Source | Used for |
|---|---|---|
| NASA C-MAPSS FD002 | train/test/RUL files (260 train, 259 test engines, 6 operating conditions) | main case: states, health index, RUL |
| NASA C-MAPSS FD001 | 100 / 100 engines, 1 operating condition | single-state contrast |
| CWRU bearings, 48 kHz drive end | `Normal_0..3`, `B007/B014/B021_0..3`, `IR007/IR014/IR021_0..3` | periodic signal, FFT, load states |

Engine sensors used: the 14 that change over life (`sensor_2, 3, 4, 7, 8, 9, 11, 12, 13, 14,
15, 17, 20, 21`). The other 7 are constant or near-constant and carry no information.

Bearings: 4,096-sample windows (85 ms at 48 kHz). Load states 0, 1, 2, 3 hp correspond to
about 1797, 1772, 1750 and 1730 rpm (CWRU's documented values; files 1 and 2 have no rpm field).

## 7. Architecture

```
n8n (schedule or manual trigger)
  -> HTTP call -> Python run (run_pipeline.py)
       Agent 1  Sensor Profiler      -> 01_sensor_profiler.md
       Agent 2  Method Selector      -> 02_method_selector.md
       Agent 3  Prognostics Analyst  -> 03_prognostics_analyst.md   (reads KNIME CSVs / runs FFT)
       Agent 4  Maintenance Planner  -> 04_maintenance_planner.md
       run summary + decisions.json  -> 00_run_summary.md
  -> n8n webhook  -> Switch on action -> alert + work-order log
KNIME (college PC): turbofan_health_rul.knwf -> knime_outputs/*.csv (committed)
```

Run folder: `runs/YYYY-MM-DD_HH-MM-SS/` (local time), one md per agent plus a summary,
`decisions.json` and any charts.

### 7.1 Agents

Each agent has deterministic tools (plain Python functions) that compute numbers, and an
LLM that reasons over those numbers. Decisions that drive behaviour go through the
Jev-style decision layer (7.2) and a code guard, so an LLM cannot pick something absurd.

1. **Sensor Profiler.** Tool computes, per stream: sampling description, length, number
   of operating states (k-Means on operating settings, or the load label for bearings),
   periodicity score, trend strength, informative vs constant sensors.
   Writes the data profile.
2. **Method Selector.** Decides z-score or FFT per stream. Evidence: periodicity score
   and samples per window. Jev-style question: "Is this signal periodic?" (probability).
   Code guard: FFT only if periodicity >= 0.25 and window >= 256 samples. The md records
   the evidence, the decision, its probability and whether the guard agreed.
3. **Prognostics Analyst.** For engines: reads KNIME outputs (states, per-state z, health
   index, RUL predictions, RMSE). For bearings: runs the FFT feature tool and per-state
   z-scores of the FFT features. Classifies each unit into a health state.
4. **Maintenance Planner.** Jev-style choice question over
   `{log_only, monitor, schedule_maintenance, ground_engine}`, given RUL, health index and
   state. Confidence below 0.70 sends the unit to `human_review`. Calls the n8n webhook
   and records the HTTP result.

### 7.2 Decision layer (Jev)

TypeSafe's Jev itself is a closed, hosted model. Ollama (0.35+) serves open Jev-style
decision models through `POST /v1/systemone` with `noul`, `choice` and `score` questions
that return probabilities. Primary: `tev1` (4B) or `nimble` (9B), chosen by the PC's
RAM. If no decision model is available, the client falls back to a documented
rule-based scorer and the md states clearly that the fallback was used. Outputs are
validated (keys present, probabilities in [0, 1], sum about 1).

The crewAI agents' reasoning text uses a small local chat model through Ollama
(`qwen2.5:3b`).

### 7.3 Actions (n8n)

Webhook `POST /webhook/turbofan-action` -> Switch on `action`:
- `ground_engine` / `schedule_maintenance`: phone alert (Telegram bot) and a work-order row
  appended to a maintenance log file.
- `monitor` / `human_review`: work-order row, flagged for review.
- `log_only`: log row only.
n8n replies with a work-order ID that the Planner writes into its md.

## 8. KNIME workflow (built-in nodes only)

`knime/turbofan_health_rul.knwf`, for FD002 (FD001 is the same workflow with k = 1):

1. CSV Reader (train), CSV Reader (test): whitespace-delimited, no header, then rename to
   the 26 standard columns.
2. k-Means (k = 6, fixed seed) on `op_setting_1..3`, fitted on train; Cluster Assigner on test.
   Output column `state`.
3. Healthy baseline: Row Filter `time_in_cycles <= 30` (train) -> Unpivot sensors ->
   GroupBy (`state`, `sensor`) -> mean, standard deviation.
4. Per-state z-score: Unpivot train and test -> Joiner on (`state`, `sensor`) ->
   Math Formula `z = (value - mean) / std` -> Pivot back to one column per sensor.
5. Health index: mean of |z| over the 14 sensors per row. Rule Engine flag `> 3`.
6. RUL label (train): GroupBy unit max cycle -> Joiner -> Math Formula
   `min(max_cycle - cycle, 125)`.
7. Random Forest Learner (Regression), 200 trees, fixed seed, on the 14 z-scores and cycle.
8. Test: keep the last cycle per engine -> Random Forest Predictor -> join `RUL_FD002`
   -> Numeric Scorer (RMSE, MAE, R²).
9. CSV Writer x 4: `knime_outputs/fd002_states.csv`, `fd002_health_index.csv`,
   `fd002_rul_predictions.csv`, `fd002_metrics.csv`.

`reference_python/` reproduces steps 2 to 8 with pandas and scikit-learn. A parity test
checks KNIME against it: z-scores equal within 1e-6 once states are matched by cluster
centre, and RMSE within 2 cycles (the two Random Forest implementations differ).

## 9. Evaluation (goes into the report)

- RUL: RMSE, MAE and R² on the FD002 and FD001 test sets, against Aman's baseline (60.6) and
  a predict-the-mean baseline.
- Health index: healthy readings flagged vs readings flagged near failure, with and without states.
- Bearings: healthy and faulty windows flagged, with a per-state baseline vs a single baseline.
- Method selection: the selector's choice for every stream, with its evidence.
- KNIME vs Python parity result.

## 10. Explainability

- One module per job; each file opens with a docstring stating its purpose, inputs and outputs.
- `engine/fft.py` is commented line by line; `docs/FFT_LINE_BY_LINE.md` explains it for the viva.
- `docs/VIVA_NOTES.md`: likely questions with short answers.

## 11. Left to the builder

- Exact md wording, chart styling and file names inside `runs/`.
- Telegram bot setup steps (needs the team's own bot token at run time, kept in `.env`).
- Which decision model (`tev1` or `nimble`) to use, based on laptop RAM.

---

## Addendum: decisions changed during the build (2026-12-08)

Recorded so the design stays truthful; each change is reflected in the code and the report.

1. **States in KNIME by rule, not k-Means.** k-Means in KNIME starts from a single random
   initialisation and can merge two flight conditions. `round(op_setting_1)` gives the same
   six FD002 states as Python's k-Means on 100% of rows, so KNIME uses the rule and the
   Profiler's k-Means result is the cross-check. Section 8 steps 2 and the parity-by-centre
   idea are replaced by this; the export file names are `fd002_baseline.csv`,
   `fd002_train_health.csv`, `fd002_test_health.csv`, `fd002_test_predictions.csv`,
   `fd002_metrics.csv`.
2. **Agent pattern, honestly stated.** Only the Planner's decision-model answer is binding
   (within the guard). The Selector's decision-model answer is advisory; the periodicity rule
   is binding. Profiler and Analyst decide with tools and fixed thresholds. All four have an
   LLM reviewer; the Planner's reviewer can send units to a person.
3. **Threshold on probability, not Ollama "confidence".** Ollama defines choice confidence as
   1 − H(p)/ln N. The 0.70 threshold is applied to the chosen option's probability.
4. **Decision batches of 4, timeout 300 s.** `tev1` works with about 2,000 tokens of context.
5. **Telegram node ships disabled** so the n8n router activates without a bot; the
   work-order file is always written.
6. **Shared-PC hardening.** Ports bound to 127.0.0.1, no auto-restart, n8n volume removed at
   the end of each session, n8n image pinned to the tested version (1.123.104, from Docker Hub because docker.n8n.io is blocked on the college network); Ollama pinned to 0.40.21.
7. **Evidence table above (section 4).** The "100 / 100 lowest-bin" figure was measured on FD001
   *training* engines; `tools/measure_previous_version.py` measures *test* engines (62 / 100).
   The previous version's RUL RMSE quoted in the report is the reproducible capped value
   (FD001 59.0, FD002 46.7). The engine periodicity range "0.03 to 0.17" was per-engine
   medians; per-series values reach 0.35, so the rule is applied to the stream median.
