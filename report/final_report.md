# State-Aware Agentic Health Monitoring for Turbofan Engines

**Course:** Fraud Analytics and Anomaly Detection · **Faculty:** Prof. Ashok Kumar Harnal  
**Group:** Akshit Kansal (065008), Aman Malhi (065010), Mayank  
**Repository:** https://github.com/065008gif/turbofan-agentic-rul  
**Submission:** 10 December 2026

---

## 1. Objective

The project brief asked for an agentic workflow that takes sensor data as input, examines
it, decides how to analyse and model it (for example, whether a z-score is enough or an
FFT is needed), guides a data-modelling engine accordingly, and then decides on and takes
suitable actions. The brief stressed that two threads of sensor data may both be normal and
simply point to different states of a device. Required elements were crewAI agents, n8n
automation, one Markdown file per agent in a date-and-time-stamped folder, KNIME (or
scikit-learn and SciPy with the FFT explained line by line), simple and well-commented
modular code, the use of Jev decision models where possible, and the Superpowers skills.

The system built for this purpose monitors two kinds of machinery. Jet engines were the
main case: their sensor levels change with flight condition as well as with wear, so a
monitor that does not separate the two either raises false alarms or misses failing
engines. A bearing vibration stream was added so that the z-score versus FFT decision was
made on real evidence in both directions.

## 2. System architecture (criterion A)

```
n8n schedule / manual trigger --HTTP--> api.py --> run_pipeline.py
  Agent 1  Sensor Profiler      --> 01_sensor_profiler.md
  Agent 2  Method Selector      --> 02_method_selector.md
  Agent 3  Prognostics Analyst  --> 03_prognostics_analyst.md   (scikit-learn engine / SciPy FFT)
  Agent 4  Maintenance Planner  --> 04_maintenance_planner.md  --webhook--> n8n: work-order file (+ optional Telegram alert)
  Run summary and decisions.json --> 00_run_summary.md
Modelling engine: operating state -> per-state z-scores -> health index -> Random Forest RUL
```

![Figure 1: architecture](../docs/screenshots/architecture.png)

### 2.0 Choice of modelling engine

The brief allowed KNIME or, alternatively, scikit-learn and SciPy with the FFT explained line
by line. The submitted pipeline used the scikit-learn and SciPy route
(`reference_python/turbofan_reference.py` for the engines, `engine/fft.py` for the bearings),
with the FFT explained line by line in Appendix A. The same engine model was also specified as
a KNIME workflow, node by node, in `docs/KNIME_BUILD_GUIDE.md` (7 parts, built-in nodes only),
together with a parity checker (`tools/compare_knime.py`) that compares KNIME's exports with
the Python engine table by table. The Prognostics Analyst was written to use KNIME's exports
only when that check reported PASS, and to run the Python engine otherwise; in the submitted
run the Python engine was used.

### 2.1 How decisions were made

No decision rested on a language model alone. Evidence always came from tested Python
tools (states, periodicity, z-scores, FFT features, remaining life). On top of that:

- The **Method Selector** asked a Jev-style decision model a yes/no (*noul*) question, "is
  this signal periodic?". The answer was recorded and compared with a fixed rule; the rule
  was binding, and any disagreement was written into the agent's Markdown.
- The **Maintenance Planner** asked the decision model to choose an action for every unit
  (*choice* question). That choice was binding unless a **code guard** objected: a predicted
  RUL of 15 cycles or less forced grounding; a chosen action with probability below 0.70,
  or two severity levels away from the evidence, went to a person.
- Every agent had a **crewAI reviewer** (an LLM agent with a role, goal and backstory) that
  read the evidence and the decisions and explained them. The Planner's reviewer could send
  individual units to a person; any reviewer's disagreement was listed in the run summary.

### 2.2 The four agents

| Agent | Decides | Evidence | Output |
|---|---|---|---|
| Sensor Profiler | number of operating states, signal character | k-Means with silhouette choice of k; periodicity score | `01_sensor_profiler.md` |
| Method Selector | z-score or FFT per stream | periodicity ≥ 0.25 and window ≥ 256 samples; Jev-style noul "is this periodic?" | `02_method_selector.md` |
| Prognostics Analyst | health state and remaining life per unit | scikit-learn engine (engines); SciPy FFT branch (bearings) | `03_prognostics_analyst.md` + charts |
| Maintenance Planner | action per unit: log, monitor, schedule maintenance, ground engine, human review | Jev-style choice per unit (4 per request), guard, LLM review | `04_maintenance_planner.md`, `decisions.json`, n8n work orders |

The Profiler and Analyst made their decisions with tools and fixed thresholds; the Selector's
decision model was advisory; the Planner's decision model was binding within the guard.

### 2.3 Jev decision models

TypeSafe's Jev is a closed, hosted model. Ollama (version 0.35 onwards) serves open
decision models with the same interface (`POST /v1/systemone`, with noul, choice and score
questions answered as probabilities). The project used the `tev1` model through that
interface; the client validated every answer (option offered, probabilities between 0 and 1,
summing to about 1). The 0.70 threshold was applied to the probability of the chosen option.
Ollama's own `confidence` field (1 − entropy / ln N) was recorded but not used as the
threshold, because with four options a 90% choice scores only about 0.69 on it. When the model was unavailable, the rules decided and the agent's Markdown said so.

### 2.4 Automation (n8n)

Two workflows were built. *Turbofan - action router* received the Planner's work orders on a
webhook, wrote the run's work-order file, optionally sent a Telegram alert listing engines to
ground and units needing a person (the Telegram node was shipped disabled, because it needs a
bot token), and replied with what it had filed; the reply was recorded in the Planner's
Markdown. *Turbofan - scheduled pipeline run* started a run every day at 07:00 or on demand
through the pipeline API (`api.py`); it was imported on the college PC, but the submitted run
was started from the terminal, because the API container needs internet access to build.
Both workflows were tested on n8n 1.123 and 2.35.5 (the version on the college PC).

### 2.5 Isolation on a shared machine

The work ran on a college PC shared with another group, whose Ubuntu Docker had no internet
access. The set-up was chosen so that nothing belonging to anyone else was changed:

- **n8n** ran in one project container (`turbofan-n8n`, port 5680, reachable only from the PC)
  started from the n8n image already on the PC, with pulling disabled, so no image was
  downloaded or re-tagged.
- **Ollama** was a separate portable copy inside the project folder, on port 11435 (the lab's
  Ollama on 11434 was not touched), running at below-normal priority with one model loaded at
  a time, and unloading after one minute idle. Its models, key and logs stayed in the folder.
- **Python** packages were installed in a virtual environment inside the project folder, with
  no pip cache left elsewhere.
- Everything the project needed was in one folder (`D:\turbofan\turbofan-agentic-rul`).

A full Docker set-up (Ollama, n8n and the API in containers) remained available in
`docker-compose.yml` for machines with internet access (`docker compose --profile full up`).

## 3. Datasets (criterion B)

| Dataset | Content | Role |
|---|---|---|
| NASA C-MAPSS FD002 | 260 training and 259 test turbofan engines run to failure, 6 operating conditions, 21 sensors, true RUL for test engines | main case: states, health index, remaining life |
| NASA C-MAPSS FD001 | 100 + 100 engines, 1 operating condition | single-state contrast |
| CWRU bearing data | 48 kHz drive-end vibration; healthy bearings at loads 0 to 3 hp; ball and inner-race faults of 0.007 to 0.021 inch at each load | periodic signal; FFT; load states |

C-MAPSS was chosen because it contains exactly the situation the brief describes: FD002
engines switch between six flight conditions, each with its own normal sensor levels, while
slowly wearing out. NASA's answer key allowed every prediction and every action to be scored.
Seven of the 21 sensors were constant within a state and were excluded.

During data preparation, three CWRU files (`Normal_2`, `IR014_1`, `IR021_3`) were found to
contain two recordings each, where reading the first recording silently returned another
load's data. The loader selected each recording by its official CWRU number.

## 4. Method

### 4.1 Operating states

For FD002, k-Means on the three operating settings with the number of clusters chosen by
silhouette score found six states. The altitude setting was always within 0.008 of 0, 10,
20, 25, 35 or 42, so the modelling engine used `round(op_setting_1)` as the state; the two
methods agreed on 100% of 53,759 rows. For the bearings, the state was the motor load.

### 4.2 z-score or FFT

The periodicity score was the highest autocorrelation of a signal after its linear trend was
removed, taken after the autocorrelation first turned negative. Engine sensors, logged once
per flight, scored a median of 0.15 (FD002) and 0.10 (FD001); bearing vibration scored 0.70.
The Method Selector therefore chose the z-score for the engines and the FFT for the bearings.

### 4.3 Engines: state-aware z-scores, health index and remaining life

- Healthy reference: the first 30 cycles of every training engine.
- z = (reading − healthy mean of the same state) / healthy standard deviation of the same state.
- Health index: mean |z| over the 14 informative sensors.
- Training label: cycles until failure, capped at 125.
- Model: Random Forest regression, 200 trees, square-root feature sampling, seed 42, trained
  on the 14 z-scores and the cycle number, tested on each test engine's last cycle.

The equivalent KNIME workflow (CSV Reader, Math Formula, Row Filter, Unpivot, GroupBy,
Joiner, Pivot, Random Forest Learner and Predictor, Numeric Scorer, CSV Writer) is given node
by node in `docs/KNIME_BUILD_GUIDE.md`; each Python step corresponds to one part (A to G).

### 4.4 Bearings: FFT features with per-load baselines

Each 4,096-sample window was transformed with SciPy's real FFT. Three features were taken:
share of energy between 2 and 6 kHz, spectral centroid, and RMS. Each was z-scored against
20 healthy windows recorded at the same load, and a window was flagged when any |z| exceeded 3.
Only held-out windows were scored. The FFT code is explained line by line in
`docs/FFT_LINE_BY_LINE.md` and in Appendix A.

## 5. Results (criterion D)

### 5.1 Operating states versus anomalies

| Stream | Baseline | Healthy flagged | Failing / faulty flagged |
|---|---|---|---|
| Engines FD002 | one for all states | 0.0% | 0.0% (last 10 cycles) |
| Engines FD002 | one per state | 0.0% | **59.0%** (last 10 cycles) |
| Bearings | load 0 only | **76.2%** | 100.0% |
| Bearings | one per load | 2.5% | 100.0% |

Ignoring operating states failed in both directions. For the engines, the swings between
flight conditions inflated the global standard deviation so much that wear became
invisible. For the bearings, healthy machines at a different load were reported as faulty.

### 5.2 Remaining useful life

| Dataset | RMSE (capped) | MAE | R² | Predict the training mean | Previous version |
|---|---|---|---|---|---|
| FD002 | **16.6 cycles** | 12.5 | 0.85 | 44.9 | 46.7 |
| FD001 | **16.5 cycles** | 12.1 | 0.83 | 41.9 | 59.0 |

The previous version of the pipeline (measured with `tools/measure_previous_version.py`)
estimated remaining life with a fixed formula and labelled all 100 FD001 test engines as
degraded, as well as all 100 training engines during their first 40, healthy, cycles.
Against uncapped truth the new model's RMSE was 28.3 (FD002) and 17.7 (FD001): FD002 has
many test engines with more than 125 cycles left, which the capped model reports as "125 or more".

![Figure 2: FD002 health index over life and predicted vs true remaining life](../results/real_run_2026-12-10/fd002_health_and_rul.png)

![Figure 3: bearing FFT features by load](../results/real_run_2026-12-10/bearing_fft_by_load.png)

### 5.3 Actions

The submitted run (`results/real_run_2026-12-10/`, run `2026-12-10_15-15-38`) was made on
the college PC in full mode: all four crewAI agents with their LLM reviewers (`qwen2.5:3b`),
the Jev-style decision model `tev1` through Ollama's `/v1/systemone` interface, and n8n. It
took 92 minutes, because both models ran on the processor.

| Planner outcome | Value |
|---|---|
| Units decided by the decision model | 287 of 287 (no rule fallback) |
| Proposals changed by the code guard | 25 (safety overrides and escalations to a person) |
| Engines truly within 15 cycles of failure | 46 |
| ... grounded | 24 |
| ... left without action | **0** |
| Engines grounded with more than 80 cycles left | 0 |
| Faulty bearing recordings actioned | 24 of 24 |
| Healthy bearing recordings actioned | 0 of 4 |
| Work orders filed by n8n | 167 |

Two guard decisions show why the guard was kept. For engine u103 the decision model chose
"monitor" (probability 0.46) although the predicted remaining life was 9 cycles; the guard
grounded it. For engine u177 the model chose "ground engine" with probability 0.51; being
below 0.70, it went to a person. The Planner's reviewer also listed five engines (u91, u98,
u99, u103, u104) whose actions it considered inconsistent with their health-index trend, and
recommended human review; this is shown in `04_maintenance_planner.md`.

A test with a deliberately reckless decision model, answering "log only" with 95%
probability for every unit, confirmed that the guard still grounded every engine predicted
to be within 15 cycles of failure.

The work-order file written by n8n is
`results/real_run_2026-12-10/work_orders_2026-12-10_15-15-38.md`.

## 6. Explainability of the code (criteria C and E)

- One module per responsibility, each opening with a docstring that states its purpose, inputs and outputs.
- Every threshold in one file (`config.py`) with the reason for its value.
- The FFT explained line by line (Appendix A); the engine model also given as a KNIME workflow, node by node.
- Automated tests for every module (Superpowers test-driven development: in each task the
  tests were written and seen to fail before the code was written; both were committed together).
- Every run leaves a readable trail: one Markdown file per agent with the evidence, the
  decision, who made it (model or rule), what the guard changed and what the reviewer said.

## 7. Use of Superpowers

The work followed the Superpowers workflow: a design document with the approaches
considered (`docs/superpowers/specs/2026-12-08-turbofan-agentic-design.md`), an
implementation plan with tasks and review focus (`docs/superpowers/plans/`), tests written
before code, and a final code review (`docs/superpowers/reviews/`).

## 8. Limitations

- C-MAPSS engines are simulated; CWRU faults were machined rather than grown in service.
- Capping RUL at 125 means long remaining lives are reported as "125 or more".
- The decision and chat models were small local models; the guard and human review
  were therefore treated as essential, not optional.
- Bearing loads were known from the recording; in service they would have to be measured.
- CWRU has one healthy recording per load, so the healthy test windows came from the same
  recording as the baseline windows (later in time, never overlapping). The 2.5% false-alarm
  rate is therefore within-recording. CWRU healthy and faulty files were also recorded in
  different sessions, which may make faults easier to separate than in service.
- The Profiler's k-Means states were used as a check; the analysis used the altitude rule,
  which matched k-Means on 100% of rows for FD002.
- The KNIME version of the engine was specified and given a parity check but was not built
  for this submission; the scikit-learn and SciPy engine permitted by the brief was used.
- On the college PC both models ran on the processor, so a full run took 92 minutes.

## Appendix A: FFT code line by line

*(content of `docs/FFT_LINE_BY_LINE.md`)*

## Appendix B: Sample agent outputs

The five Markdown files of the submitted run are in `results/real_run_2026-12-10/`
(`00_run_summary.md` to `04_maintenance_planner.md`), with `decisions.json` and the charts.
