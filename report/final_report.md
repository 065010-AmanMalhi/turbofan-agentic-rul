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
  Agent 3  Prognostics Analyst  --> 03_prognostics_analyst.md   (KNIME exports / SciPy FFT)
  Agent 4  Maintenance Planner  --> 04_maintenance_planner.md  --webhook--> n8n: work-order file + Telegram alert
  Run summary and decisions.json --> 00_run_summary.md
KNIME turbofan_health_rul.knwf: operating state -> per-state z-scores -> health index -> Random Forest RUL -> CSV exports
```

*[Figure 1: architecture diagram — insert `docs/screenshots/architecture.png`]*

### 2.1 The pattern inside every agent

Each agent followed the same four-step pattern, so that no decision rested on a language
model alone:

1. **Tools:** tested Python functions computed the evidence (states, periodicity,
   z-scores, FFT features, remaining life).
2. **Decision model:** a Jev-style model returned a typed decision with probabilities
   (a *noul* yes/no question or a *choice* among actions).
3. **Code guard:** fixed rules accepted the decision, overrode it for safety, or sent it
   to a person when confidence was below 0.70 or the decision was two levels away from the evidence.
4. **crewAI reviewer:** an LLM agent with a role, goal and backstory read the evidence and the
   proposed decisions, explained them, and could flag units for human review.

### 2.2 The four agents

| Agent | Decides | Evidence | Output |
|---|---|---|---|
| Sensor Profiler | number of operating states, signal character | k-Means with silhouette choice of k; periodicity score | `01_sensor_profiler.md` |
| Method Selector | z-score or FFT per stream | periodicity ≥ 0.25 and window ≥ 256 samples; Jev-style noul "is this periodic?" | `02_method_selector.md` |
| Prognostics Analyst | health state and remaining life per unit | KNIME exports (engines); FFT branch (bearings) | `03_prognostics_analyst.md` + charts |
| Maintenance Planner | action per unit: log, monitor, schedule maintenance, ground engine, human review | Jev-style choice per unit (16 per request), guard, LLM review | `04_maintenance_planner.md`, `decisions.json`, n8n work orders |

### 2.3 Jev decision models

TypeSafe's Jev is a closed, hosted model. Ollama (version 0.35 onwards) serves open
decision models with the same interface (`POST /v1/systemone`, with noul, choice and score
questions answered as probabilities). The project used the `tev1` model through that
interface; the client validated every answer (option offered, probabilities between 0 and 1,
summing to about 1). When the model was unavailable, the rules decided and the agent's Markdown said so.

### 2.4 Automation (n8n)

Two workflows were built. *Turbofan - scheduled pipeline run* started a run every day at
07:00 or on demand, through the pipeline API. *Turbofan - action router* received the
Planner's work orders on a webhook, wrote the run's work-order file, sent a Telegram alert
listing engines to ground and units needing a person, and replied with what it had filed;
the reply was recorded in the Planner's Markdown.

### 2.5 Isolation on a shared machine

All services ran in project-specific Docker containers (`turbofan-ollama`, `turbofan-n8n`,
`turbofan-api`) on non-default ports (11435, 5680, 8765), so the project could not interfere
with other users of the same college PC.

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
20, 25, 35 or 42, so the KNIME workflow used `round(op_setting_1)` as the state; the two
methods agreed on 100% of 53,759 rows. For the bearings, the state was the motor load.

### 4.2 z-score or FFT

The periodicity score was the highest autocorrelation of a signal after its linear trend was
removed, taken after the autocorrelation first turned negative. Engine sensors, logged once
per flight, scored a median of 0.15 (FD002) and 0.10 (FD001); bearing vibration scored 0.70.
The Method Selector therefore chose the z-score for the engines and the FFT for the bearings.

### 4.3 Engines: state-aware z-scores, health index and remaining life (KNIME)

- Healthy reference: the first 30 cycles of every training engine.
- z = (reading − healthy mean of the same state) / healthy standard deviation of the same state.
- Health index: mean |z| over the 14 informative sensors.
- Training label: cycles until failure, capped at 125.
- Model: Random Forest regression, 200 trees, square-root feature sampling, seed 42, trained
  on the 14 z-scores and the cycle number, tested on each test engine's last cycle.

*[Figure 2: KNIME workflow — insert `docs/screenshots/knime_workflow.png`]*

A Python copy of the workflow (`reference_python/`) was used to verify the KNIME exports
(`tools/compare_knime.py`; result in `results/knime_parity_fd002.md`).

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

| Dataset | RMSE (capped) | MAE | R² | Predict-the-mean RMSE |
|---|---|---|---|---|
| FD002 | **16.6 cycles** | 12.5 | 0.85 | 42.9 |
| FD001 | **16.5 cycles** | 12.1 | 0.83 | 40.1 |

The previous version of the pipeline had an RMSE of 60.6 cycles on FD001 and labelled all
100 engines as degraded, including in their first 40 healthy cycles.

*[Figure 3: health index over life and predicted vs true RUL — `results/sample_run/fd002_health_and_rul.png`]*

### 5.3 Actions

Scored against NASA's true remaining life: 46 test engines were truly within 15 cycles of
failure; none was left without action (27 grounded, the rest scheduled for maintenance or
sent for human review), and no engine with more than 80 cycles left was grounded. All 24
faulty bearing recordings received an action and none of the 4 healthy ones did.

A test with a deliberately reckless decision model, answering "log only" with 95%
confidence for every unit, confirmed that the guard still grounded every engine predicted
to be within 15 cycles of failure.

*[Figure 4: Telegram alert and work-order file — `docs/screenshots/`]*

## 6. Explainability of the code (criteria C and E)

- One module per responsibility, each opening with a docstring that states its purpose, inputs and outputs.
- Every threshold in one file (`config.py`) with the reason for its value.
- The FFT explained line by line (Appendix A); the KNIME workflow annotated by part.
- 34 automated tests, written before the code they test (Superpowers test-driven development).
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

## Appendix A: FFT code line by line

*(content of `docs/FFT_LINE_BY_LINE.md`)*

## Appendix B: Sample agent outputs

*(the five Markdown files from `results/sample_run/`)*
