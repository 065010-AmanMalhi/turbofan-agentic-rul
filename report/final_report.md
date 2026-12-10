<div class="cover">
<div class="cover-top">FORE School of Management · PGDM (Big Data Analytics)<br>Fraud Analytics and Anomaly Detection · Prof. Ashok Kumar Harnal</div>
<h1 class="cover-title">State-Aware Agentic Health Monitoring</h1>
<div class="cover-sub">An agentic workflow that tells a machine's <em>operating state</em> apart from its <em>wear</em>, chooses between z-score and FFT on evidence, predicts remaining life, and acts through n8n, with Jev decision models under a safety guard</div>
<img class="cover-img" src="../docs/screenshots/architecture.png">
<div class="kpis">
<div class="kpi"><b>16.6</b><span>cycles remaining-life error (RMSE) on 259 unseen engines, vs 44.9 for a naive baseline</span></div>
<div class="kpi"><b>0 of 46</b><span>engines within 15 cycles of failure left without action in the real run</span></div>
<div class="kpi"><b>47</b><span>cycles median early warning, all 260 engines warned, no false alarm in early life</span></div>
<div class="kpi"><b>76% → 2.5%</b><span>false alarms on healthy bearings once each load is treated as its own state</span></div>
</div>
<div class="cover-foot"><b>Group:</b> Akshit Kansal (065008) · Aman Malhi (065010) · Mayank<br>
<b>Repository:</b> github.com/065008gif/turbofan-agentic-rul · <b>Submitted:</b> 10 December 2026</div>
</div>

## Executive summary

**The problem.** A sensor reading only means something against the right "normal". A jet
engine's temperatures and pressures change every time it changes altitude, so two engines can
read very differently while both are perfectly healthy; they are simply in different operating
states. A monitor that ignores this either drowns in false alarms or misses failing engines.
The project brief asked for an agentic workflow that examines sensor data, decides how to
analyse it (z-score or FFT), guides a modelling engine, and then decides on and takes action,
while respecting exactly this point.

**What was built.** Four crewAI agents ran in sequence on three real datasets (NASA C-MAPSS
turbofan engines FD002 and FD001, and CWRU bearing vibration). The **Sensor Profiler** found the
operating states; the **Method Selector** measured whether each signal repeats and chose z-score or
FFT; the **Prognostics Analyst** built a state-aware health index and predicted remaining useful
life (RUL) with a Random Forest; the **Maintenance Planner** asked a Jev-style decision model
(`tev1`) for an action per unit, passed every proposal through a code safety guard and an LLM
reviewer, and sent the work orders to **n8n**, which filed them. Every agent wrote its evidence and
decision to a Markdown file in a date-and-time-stamped folder.

**What it achieved** (real run, college PC, 10 December 2026):

<div class="kpis small">
<div class="kpi"><b>59%</b><span>of near-failure engine readings flagged with per-state baselines; 0% without them</span></div>
<div class="kpi"><b>67%</b><span>of RUL predictions within ±15 cycles of the truth</span></div>
<div class="kpi"><b>287</b><span>units decided by the Jev model; 25 changed by the guard, 22 sent to a person</span></div>
<div class="kpi"><b>24 / 24</b><span>faulty bearing recordings actioned; 0 of 4 healthy ones</span></div>
<div class="kpi"><b>167</b><span>maintenance work orders filed automatically by n8n</span></div>
<div class="kpi"><b>₹24 cr</b><span>illustrative cost for 259 engines, vs ₹690 cr run-to-failure and ₹65 cr time-based</span></div>
</div>

**What sets it apart.**

1. **States are modelled, not ignored.** Every reading was compared only with healthy readings of
   the same flight condition (engines) or the same motor load (bearings). Removing this one step made
   the engine monitor blind (0% of near-failure readings flagged) and the bearing monitor useless
   (76% false alarms).
2. **The method is chosen on evidence.** z-score or FFT was decided per stream from a measured
   periodicity score (engines 0.14, bearings 0.72), not hard-coded.
3. **The AI is never trusted alone.** The decision model's proposals were binding only inside a code
   guard. In the real run the model, left alone, would have left **2 engines within 15 cycles of failure
   without action** (u103 and u111); the guard grounded one and sent the other to a person.
4. **Everything is scored against the truth.** NASA's true remaining life and CWRU's fault labels
   were used to score every prediction and every action, not just to train.
5. **It ran on a shared PC without touching anyone else.** Own containers, own ports, own Ollama,
   one folder; nothing pulled, nothing global.

## 1. Objective and scope {.pb}

The brief asked for: an agentic workflow that takes sensor data, examines it, decides how to
analyse and model it (z-score or FFT), guides a data-modelling engine, then decides on and takes
suitable actions; awareness that two threads of data can both be normal and simply reflect
different states of a device; crewAI for the agents and n8n for automation; one Markdown file per
agent in a date-and-time-stamped folder; KNIME, or scikit-learn and SciPy with the FFT explained line
by line; simple, modular, commented code; Jev decision models where possible; and the Superpowers
skills. Section 9 maps each requirement to where it was met.

Two kinds of machinery were monitored. **Jet engines** were the main case: their sensor levels move
with flight condition and with wear, and NASA's answer key allowed every prediction to be scored.
A **bearing vibration** stream was added so that the z-score versus FFT decision was made on real
evidence in both directions: a slow, once-per-flight signal and a fast, periodic one.

## 2. System architecture (criterion A)

![The four agents, the modelling engine, the local models and n8n. Every agent writes one Markdown file into `runs/<date>_<time>/`.](../docs/screenshots/architecture.png)

### 2.1 The four agents

| Agent | Decides | Evidence it uses | Who decides | Output |
|---|---|---|---|---|
| 1 Sensor Profiler | how many operating states; what kind of signal | k-Means with silhouette choice of k; periodicity score | tool | `01_sensor_profiler.md` |
| 2 Method Selector | z-score or FFT, per stream | periodicity ≥ 0.25 and window ≥ 256 samples; Jev *noul* question "is this periodic?" | rule binding, model recorded | `02_method_selector.md` |
| 3 Prognostics Analyst | health state and remaining life per unit | state z-scores, health index, Random Forest RUL; FFT features for bearings | tools and fixed thresholds | `03_prognostics_analyst.md` + charts |
| 4 Maintenance Planner | one of five actions per unit | Jev *choice* question per unit (4 per request) | model binding inside the guard | `04_maintenance_planner.md`, `decisions.json`, n8n |

Every agent also had a **crewAI reviewer**: an LLM agent (`qwen2.5:3b`) with a role, goal and
backstory that read the evidence and the decision and explained it. The Planner's reviewer could
send individual units to a person; any reviewer's disagreement was listed in `00_run_summary.md`.

### 2.2 How a decision is made: evidence, model, guard, person

No decision rested on a language model alone. Tested Python tools produced the evidence (states,
periodicity, z-scores, FFT features, remaining life). The Planner then asked the decision model to
choose, for every unit, one of *log only, monitor, schedule maintenance, ground engine, human review*.
The **code guard** then applied three fixed rules:

- a predicted remaining life of **15 cycles or less forces grounding**, whatever the model chose;
- a chosen option with **probability below 0.70 goes to a person**;
- a choice **two severity levels away** from what the evidence implies goes to a person.

If the model was unreachable, fixed rules (15, 40 and 80 cycles) decided and the Markdown said so.

### 2.3 Jev decision models

TypeSafe's Jev models answer structured questions (*noul* yes/no, *choice*, *score*) with
probabilities instead of free text. Ollama (0.35 onwards) serves open decision models through the
same interface, `POST /v1/systemone`. The project used `tev1` through that interface. The client
validated every answer (the option was one offered, probabilities between 0 and 1 and summing to
about 1). The 0.70 threshold was applied to the probability of the chosen option; Ollama's own
`confidence` field (1 − entropy / ln N) was recorded but not used, because with four options a
90% choice scores only about 0.69 on it.

### 2.4 Automation with n8n

*Turbofan - action router* received the Planner's work orders on a webhook, wrote the run's
work-order file, could send a Telegram alert (shipped disabled, as it needs a bot token) and replied
with what it had filed; the reply was written into the Planner's Markdown. *Turbofan - scheduled
pipeline run* starts a run daily at 07:00 or on demand through the pipeline API (`api.py`). Both
workflows were tested on n8n 1.123 and 2.35.5.

## 3. Datasets (criterion B)

| Dataset | Content | Role in the project |
|---|---|---|
| NASA C-MAPSS **FD002** | 260 training and 259 test turbofan engines run to failure; 6 flight conditions; 21 sensors; true RUL of every test engine | main case: states, health index, remaining life, actions |
| NASA C-MAPSS **FD001** | 100 + 100 engines, 1 flight condition | single-state contrast |
| **CWRU** bearing data | 48 kHz drive-end vibration; healthy bearings at loads 0 to 3 hp; ball and inner-race faults of 0.007 to 0.021 inch at each load; 28 recordings cut into 520 windows of 4,096 samples | periodic signal, FFT, load as the operating state |

C-MAPSS was chosen because it contains exactly the situation the brief describes. Seven of the 21
sensors were constant within a state and were excluded, leaving 14. During preparation, three CWRU
files (`Normal_2`, `IR014_1`, `IR021_3`) were found to hold two recordings each, where reading the
first one silently returned another load's data; the loader selected each recording by its official
CWRU number.

## 4. Method

### 4.1 Operating states: the same engine, a different "normal"

![Left: FD002 readings per flight condition. Right: sensor_11 during the first 30 cycles of every engine, when all of them were healthy. The level is set by the flight condition, not by wear.](figures/f02_operating_states.png)

The Profiler clustered the three operating settings with k-Means and chose k by silhouette score:
**six states** for FD002 and one for FD001. The altitude setting was always within 0.008 of 0, 10,
20, 25, 35 or 42 thousand feet, so the modelling engine used `round(op_setting_1)` as the state; the
two methods agreed on **100% of 53,759 rows**. For the bearings, the state was the motor load.

![The same sensor on the same engine. Raw (left), it jumps between levels with every change of flight condition. As a z-score against healthy readings of its own state (right), the slow rise caused by wear becomes visible.](figures/f03_raw_vs_state_z.png)

### 4.2 Choosing z-score or FFT on evidence

![Periodicity score of 560 engine sensor series and 160 bearing windows. Engine sensors, logged once per flight, do not repeat; bearing vibration does.](figures/f10_periodicity_evidence.png)

The periodicity score was the highest autocorrelation of a signal after its linear trend was
removed, taken after the autocorrelation first turned negative. Engine sensor series scored a median
of **0.14**; bearing windows **0.72**. The Method Selector therefore chose the **z-score for the
engines** and the **FFT for the bearings**. An FFT of a once-per-flight series would have been
meaningless: in the previous version of the pipeline, the "dominant frequency" of 62 of 100 FD001
test engines was simply the lowest frequency bin.

### 4.3 Engines: state-aware health index and remaining life

- **Healthy reference:** the first 30 cycles of every training engine.
- **z-score:** (reading − healthy mean of the same state) / healthy standard deviation of the same state, for each of the 14 sensors.
- **Health index:** the mean |z| over the 14 sensors: about 0.8 when healthy, rising towards failure.
- **Training label:** cycles until failure, capped at 125 (early in life, remaining life cannot be told apart from new).
- **Model:** Random Forest regression, 200 trees, square-root feature sampling, seed 42, trained on the 14 z-scores and the cycle number; tested on the last cycle of each of NASA's 259 separate test engines.

![Health index of all 260 training engines over their last 250 cycles (blue), with the median (black). With one baseline for all states (orange) the index stays flat: the swings between flight conditions hide the wear.](figures/f04_health_index_over_life.png)

The same engine was also specified as a KNIME workflow, node by node (`docs/KNIME_BUILD_GUIDE.md`,
parts A to G), with a parity checker (`tools/compare_knime.py`). As the brief allowed, the submitted
pipeline used the scikit-learn and SciPy route, with the FFT explained line by line (Appendix A).

### 4.4 Bearings: FFT features with one baseline per load

Each 4,096-sample window (85 ms) was transformed with SciPy's real FFT. Three features were taken:
the **share of energy between 2 and 6 kHz**, the **spectral centroid** and the **RMS**. Each was z-scored
against 20 healthy windows recorded at the same load, and a window was flagged when any |z|
exceeded 3. Only held-out windows were scored.

![Average vibration spectrum at motor load 0. Both fault types move energy into the 2 to 6 kHz band, where impacts ring the bearing housing.](figures/f09_bearing_spectra.png)

## 5. Results (criterion D)

### 5.1 Why operating states matter: the ablation

![Share of readings flagged, with one baseline for everything (orange) and one baseline per state (blue).](figures/f11_states_ablation.png)

| Stream | Baseline | Healthy flagged (false alarms) | Failing / faulty flagged (caught) |
|---|---|---|---|
| Engines FD002 | one for all states | 0.0% | **0.0%** (last 10 cycles) |
| Engines FD002 | one per state | 0.0% | **59.0%** (last 10 cycles) |
| Bearings | load 0 only | **76.2%** | 100.0% |
| Bearings | one per load | **2.5%** | 100.0% |

Ignoring operating states failed in **both** directions. For the engines, the swings between flight
conditions inflated the global standard deviation so much that wear became invisible. For the
bearings, healthy machines at a different load were reported as faulty. This is the brief's central
point, measured.

### 5.2 Early warning

![Cycles between the first alarm and failure for each of the 260 training engines, at a watch level (health index above 1.5) and at the flag level (above 3).](figures/f05_early_warning_lead_time.png)

At a **watch level** of 1.5 on the 5-cycle mean health index, **all 260 engines were warned, a median of
47 cycles before failure** (90% at least 28 cycles before), and **no engine raised an alarm in its first 60
cycles**. The stricter flag level of 3 warned 192 engines, a median of 10.5 cycles ahead. With states
ignored, only 1 of 260 engines was ever warned at the watch level. Remaining-life prediction (5.3)
was used for the actions because it gives a number of cycles, not only an alarm.

### 5.3 Remaining useful life

![Left: predicted vs true remaining life for the 259 test engines; the shaded band is ±15 cycles. Right: distribution of the errors.](figures/f06_predicted_vs_true_rul.png)

| Dataset | RMSE (capped) | MAE | R² | Predict the training mean | Previous version |
|---|---|---|---|---|---|
| FD002 (6 states) | **16.6 cycles** | 12.5 | 0.85 | 44.9 | 46.7 |
| FD001 (1 state) | **16.5 cycles** | 12.1 | 0.83 | 41.9 | 59.0 |

![RMSE against two baselines: predicting the training mean, and the previous version of the pipeline, which used a fixed formula.](figures/f08_model_comparison.png)

67% of predictions fell within ±15 cycles. Against uncapped truth the RMSE was 28.3 (FD002) and 17.7
(FD001): FD002 has many test engines with more than 125 cycles left, which the capped model reports as
"125 or more". The previous version labelled all 100 FD001 test engines as degraded.

![Feature importance in the Random Forest. After the cycle count, the state z-scores of sensors 11, 4 and 15 carried most of the information.](figures/f07_feature_importance.png)

### 5.4 Actions taken in the real run

The submitted run (`results/real_run_2026-12-10/`, run `2026-12-10_15-15-38`) was made on the college PC
in full mode: four crewAI agents with LLM reviewers, the Jev-style decision model `tev1` through
`/v1/systemone`, and n8n. It took 92 minutes, because both models ran on the processor.

![Final action for every FD002 test engine against its true remaining life. All 46 engines within 15 cycles of failure received maintenance, grounding or a person's review; none with more than 80 cycles left was grounded.](figures/f12_actions_vs_truth.png)

| Scored against the true remaining life | Decision model alone | Model + guard (final) |
|---|---|---|
| Engines within 15 cycles of failure left without action | **2** (u103, u111) | **0** |
| Engines grounded with more than 80 cycles left | 0 | 0 |
| Faulty bearing recordings actioned | 24 of 24 | 24 of 24 |
| Healthy bearing recordings actioned | 0 of 4 | 0 of 4 |

![What tev1 proposed (rows) against the final action (columns). The off-diagonal cells are the 25 proposals the guard changed: grounding forced by a short predicted life, and low-probability decisions sent to a person.](figures/f13_guard_effect.png)

Two cases show why the guard was kept. For **u103** the model chose *monitor* with probability 0.46
although the predicted remaining life was 9 cycles (true: 8); the guard grounded it. For **u111** the
model chose *monitor* with probability 0.58 (true remaining life: 9); below 0.70, it went to a person.
The Planner's reviewer also flagged five engines (u91, u98, u99, u103, u104) whose actions it judged
inconsistent with their health-index trend, and recommended human review.

![Probability of the option tev1 chose. Most decisions were confident; the uncertain ones (below 0.70) were routed to a person.](figures/f14_decision_confidence.png)

n8n received **167 work orders** (every unit not logged only) and filed them in
`work_orders_2026-12-10_15-15-38.md`; its reply was recorded in `04_maintenance_planner.md`.

### 5.5 What it is worth: an illustrative cost comparison

![Estimated cost for the 259 test engines under three policies, using assumed costs per engine.](figures/f15_cost_comparison.png)

With assumed costs per engine (in-service failure ₹15 crore; grounding ₹60 lakh; planned shop visit
₹25 lakh; engineer's review ₹50,000), running to failure would have cost about **₹690 crore** (46
failures), servicing every engine on a schedule about **₹65 crore**, and acting on this system's
decisions about **₹24 crore**, with no in-service failure. The costs are assumptions, not airline data;
the point is the ranking, which holds across a wide range of assumptions because a missed failure
costs far more than a planned visit.

## 6. The real run on a shared college PC

The college PC was shared with another group, and its Ubuntu Docker had no internet access. The
set-up was designed so that nothing belonging to anyone else was changed:

| Component | How it ran | Why it was safe |
|---|---|---|
| n8n | one project container `turbofan-n8n` on port 5680, reachable only from the PC | started from the n8n image already on the PC with pulling disabled: no image downloaded or re-tagged |
| Ollama | a portable copy inside the project folder, port 11435 | the lab's Ollama on 11434 untouched; below-normal priority, one model at a time, unloaded after 1 minute idle |
| Python | virtual environment inside the project folder | nothing installed for the whole PC; no pip cache left elsewhere |
| Files | one folder, `D:\turbofan\turbofan-agentic-rul` | models, keys and logs stayed inside it |

A full Docker set-up (Ollama, n8n and the API in containers) remains available for machines with
internet access (`docker compose --profile full up`).

## 7. Explainability of the code (criteria C and E)

- **One module per responsibility**, each opening with a docstring stating its purpose, inputs and outputs: `engine/` (loaders, profiling, method rule, states, z-scores, FFT, bearing branch), `decision/` (Jev client, guard rules), `agents/` (four agents, reviewer, run folder).
- **Every threshold in one file** (`config.py`), each with the reason for its value.
- **The FFT explained line by line** (Appendix A, `docs/FFT_LINE_BY_LINE.md`).
- **43 automated tests**, written before the code in each task (Superpowers test-driven development).
- **Every run leaves a readable trail**: one Markdown file per agent with the evidence, the decision, who made it (model or rule), what the guard changed and what the reviewer said.
- **A results dashboard** (`results/real_run_2026-12-10/dashboard.html`, built by `tools/build_dashboard.py`) shows the headline numbers, every agent's output, every unit's decision with search and filters, and all figures, in one file that opens without internet.
- **Every figure in this report is reproducible** with `python tools/make_report_figures.py`.

## 8. Use of Superpowers

The work followed the Superpowers workflow: brainstorming and a design document with the approaches
considered (`docs/superpowers/specs/2026-12-08-turbofan-agentic-design.md`); an implementation plan
with tasks and review focus (`docs/superpowers/plans/`); test-driven development, with tests written
and seen to fail before the code; and an independent code review whose findings were all fixed
(`docs/superpowers/reviews/2026-12-08-code-review.md`).

## 9. Requirements checklist

| Requirement in the brief | Where it was met |
|---|---|
| Agentic workflow: examine, decide the analysis, guide the engine, decide and act | four agents, Sections 2 and 5.4 |
| Two normal threads can reflect different states | per-state baselines, Sections 4.1 and 5.1 |
| z-score or FFT decided by the workflow | Method Selector, Section 4.2 |
| crewAI | four agents with crewAI reviewers (`agents/`) |
| n8n | action router and scheduled run (`automation/`), 167 work orders filed |
| One md file per agent, date-and-time-stamped folder | `runs/<date>_<time>/`; real run in `results/real_run_2026-12-10/` |
| KNIME, or scikit-learn/SciPy with the FFT explained line by line | scikit-learn/SciPy engine; Appendix A; KNIME build guide |
| Simple, modular, commented code | Section 7 |
| Jev models where possible | `tev1` via `/v1/systemone`, Sections 2.3 and 5.4 |
| Superpowers | Section 8 |
| Dataset from GitHub, Kaggle or IEEE DataPort | NASA C-MAPSS and CWRU (open data), Section 3 |

## 10. Limitations and future work

- C-MAPSS engines are simulated; CWRU faults were machined rather than grown in service.
- Capping RUL at 125 means long remaining lives are reported as "125 or more".
- The decision and chat models were small local models; the guard and human review were therefore treated as essential. Both ran on the processor, so a full run took 92 minutes.
- CWRU has one healthy recording per load, so healthy test windows came from the same recording as the baseline windows (later in time, never overlapping); the 2.5% false-alarm rate is within-recording.
- The costs in 5.5 are assumptions; a real deployment would use the operator's own figures.
- The KNIME version of the engine was specified and given a parity check but not built for this submission.
- **Next steps:** the watch level as a sixth action; prediction intervals for remaining life; a GPU for faster runs; live streaming input through n8n.

## 11. Conclusion

The project showed, with numbers, the brief's central idea: a reading is only abnormal against the
normal of its own operating state. Building that into the analysis turned a blind engine monitor
into one that warned every engine a median of 47 cycles before failure, and cut bearing false alarms
from 76% to 2.5%. On top of that, the agents chose their own method from evidence, predicted remaining
life to within 16.6 cycles, and decided actions with a Jev model whose mistakes were caught by a code
guard and a human reviewer, so that, in the real run, no engine close to failure was left without action.

## Appendix A: FFT code line by line {.pb}

*(content of `docs/FFT_LINE_BY_LINE.md`)*

## Appendix B: Run summary of the submitted run

The five Markdown files of the submitted run are in `results/real_run_2026-12-10/`
(`00_run_summary.md` to `04_maintenance_planner.md`), with `decisions.json`, the charts, the n8n
work-order file and the interactive `dashboard.html`. The run summary follows.
