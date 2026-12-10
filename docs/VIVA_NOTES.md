# Viva notes: likely questions, short answers

Every number below comes from `results/` or a run folder in `runs/`.

## The big picture

**Q. What does the system do, in one breath?**
It looks at each sensor stream, works out its operating states and whether the signal
repeats, picks z-score or FFT from that evidence, runs the analysis (a scikit-learn engine for
the engines, SciPy FFT for the bearings), predicts remaining life, decides a maintenance action per unit
with a decision model checked by a safety guard, and n8n files the work orders and sends the alert.

**Q. Why two datasets?**
The brief's central decision is z-score vs FFT. With engine data alone the agent would
always pick z-score, so the decision would never really be tested. The bearing data
repeats thousands of times a second, so the same agent, with the same rule, picks FFT.

**Q. What is the "states vs anomalies" point, and how was it shown?**
A different operating condition shifts sensor levels without anything being wrong.
- Engines (FD002, 6 flight conditions): one global baseline → 0% of readings in the last
  10 cycles before failure flagged (the regime swings hide the wear); one baseline per
  state → 59% flagged, with 0% of healthy readings flagged.
- Bearings (4 motor loads): baseline from load 0 only → 76% of healthy windows flagged
  as faulty; baseline per load → 2.5%, with 100% of faulty windows caught.

## Data

**Q. What is C-MAPSS?** NASA's simulated turbofan engines run to failure. Each training
engine starts healthy and runs until it fails; test engines stop at some point before
failure and NASA gives their true remaining life (`RUL_FD002.txt`). FD002 has 260 training
and 259 test engines, 6 operating conditions, 21 sensors.

**Q. Why 14 sensors, not 21?** The other 7 are constant or almost constant within a state,
so they carry no wear information (`config.INFORMATIVE_SENSORS`).

**Q. What is CWRU?** Case Western Reserve University's bearing test rig: a motor with
healthy bearings and bearings with machined faults (ball, inner race; 0.007 to 0.021 inch),
at loads 0 to 3 hp, accelerometer sampled at 48 kHz.

**Q. Any data problems found?** Yes. Some CWRU files hold two recordings (`Normal_2`,
`IR014_1`, `IR021_3`), and taking the first one silently gives the wrong load's data. The
loader picks each recording by its official CWRU number.

## Methods

**Q. How are operating states found?** The Profiler agent clusters the 3 operating settings
with k-Means and picks k by silhouette score: 6 for FD002, 1 for FD001. The engine uses
`round(op_setting_1)` (altitude), which gives the same 6 groups on 100% of rows; that check
is written in `01_sensor_profiler.md`.

**Q. z-score formula?** z = (reading − mean of healthy readings in the same state) / their
standard deviation. "Healthy" = first 30 cycles of every training engine.

**Q. Health index?** Mean |z| over the 14 sensors. About 0.8 when healthy (the average size of a
normal z-score), above 3 near failure.

**Q. How does the selector decide z-score or FFT?** Periodicity score = best autocorrelation
after removing the trend. FFT if ≥ 0.25 and the window has ≥ 256 samples. Measured: engines
0.10 to 0.15 (median), bearings 0.70.

**Q. Explain the FFT.** See `docs/FFT_LINE_BY_LINE.md` (15 numbered lines).

**Q. Why Random Forest for RUL?** It handles non-linear wear curves, needs no feature
scaling, also exists as a built-in KNIME node, and is explainable (feature importance).
200 trees, square-root feature sampling, seed 42.

**Q. Why cap RUL at 125?** Early in life an engine looks new, so "250 cycles left" and
"180 cycles left" cannot be told apart. Capping the training label is standard practice
for this dataset.

**Q. How accurate is it?** FD002: RMSE 16.6 cycles against capped truth on 259 unseen test
engines (28.3 against uncapped truth). Predicting the average training label for everyone
gives 44.9; the team's first pipeline gave 46.7 (FD001: 16.5 vs 41.9 vs 59.0). Script:
`tools/measure_previous_version.py`.

## Agents and decisions

**Q. What do the agents actually decide?** Profiler: number of states (k-Means + silhouette).
Selector: z-score or FFT (the decision model's answer is recorded and compared, the code rule
is binding). Analyst: health state per unit (fixed thresholds on engine / FFT results). Planner:
action per unit (decision model, binding unless the safety guard objects; the LLM reviewer can
send units to a person). Every reviewer comments; disagreements are listed in the run summary.

**Q. Where is Jev?** TypeSafe's Jev is closed and hosted. Ollama serves open Jev-style
decision models with the same API (`/v1/systemone`, noul / choice / score questions with
probabilities). The Selector asks a noul ("is this periodic?"); the Planner asks a choice
(which action) for every unit, 4 units per request (tev1 works with about 2,000 tokens of context).

**Q. What if the decision model is wrong?** The guard: if predicted RUL ≤ 15, the engine
is grounded whatever the model says; probability of the chosen action below 0.70 → human
review (not Ollama's 'confidence', which measures how spread out all the probabilities are:
with 4 options a 90% pick scores only about 0.69); a choice two
levels away from the evidence → human review. A test feeds a model that always says
"log_only" with 95% probability; every critical engine is still grounded.

**Q. How do you know the actions are good?** They are scored against NASA's true RUL:
of the 46 test engines that were truly within 15 cycles of failure, none was left without
action (27 grounded, the rest sent to the shop). All 24 faulty bearing recordings got an
action; none of the 4 healthy ones did.

**Q. What does n8n do?** Two workflows. (1) A schedule / manual trigger that starts a
pipeline run through the API. (2) A webhook the Planner posts to: it writes the run's
work-order file and sends a Telegram alert, then replies with what it filed; the reply is
written into `04_maintenance_planner.md`.

**Q. Where are the md files?** `runs/YYYY-MM-DD_HH-MM-SS/`: `00_run_summary.md` and one per agent (01 to 04).

## Engineering

**Q. Why not KNIME?** The brief allowed scikit-learn and SciPy instead of KNIME, provided the
FFT is explained line by line (`docs/FFT_LINE_BY_LINE.md`). The same engine is written as a
KNIME workflow, node by node, in `docs/KNIME_BUILD_GUIDE.md` (parts A to G map one-to-one to
the Python steps), and `tools/compare_knime.py` would check a KNIME build against the Python
engine (baseline within 0.1%, health index within 0.1%, RUL RMSE within 2 cycles). The
Analyst uses KNIME's exports only if that check passes; otherwise it runs the Python engine,
which is what happened in the submitted run.

**Q. What happened in the real run?** `results/real_run_2026-12-10/`: tev1 decided all 287
units; the guard changed 25 (for example u103: model said "monitor" at 0.46 with 9 cycles
left, so the guard grounded it); 46 truly critical engines, 0 left without action; bearings
24 of 24 faulty actioned, 0 of 4 healthy; n8n filed 167 work orders; 92 minutes on CPU.

**Q. Superpowers?** Design (`docs/superpowers/specs/`), plan (`docs/superpowers/plans/`),
tests for every module (`tests/`), code review (`docs/superpowers/reviews/`).

**Q. Limitations?** Engine data is simulated; the RUL cap means long remaining lives are
reported as "125+"; CWRU faults are machined, not natural wear; the decision models are
small local models, so the guard and human review matter. Bearing healthy test windows come
from the same recording as the baseline windows (CWRU has one healthy recording per load), and
CWRU healthy and faulty files were recorded in different sessions.

## New numbers to quote (report Section 5)

**Q. What would have happened without the guard?** Scored against NASA's truth, the decision model
alone would have left 2 engines within 15 cycles of failure without action: u103 (model said
"monitor" at 0.46, 9 cycles predicted, 8 true) and u111 ("monitor" at 0.58, 9 true). The guard
grounded u103 and sent u111 to a person. Final: 0 of 46 left without action.

**Q. How early does it warn?** At a watch level of 1.5 (5-cycle mean health index), all 260
training engines were warned, median 47 cycles before failure, 90% at least 28 cycles before, and
none in its first 60 cycles. With states ignored, 1 of 260 was ever warned.

**Q. Which sensors matter?** After the cycle count (0.21), the state z-scores of sensor 11 (0.19),
sensor 4 (0.14) and sensor 15 (0.12).

**Q. Business value?** With assumed costs (failure ₹15 cr, grounding ₹60 lakh, shop visit ₹25 lakh,
review ₹50,000): run-to-failure about ₹690 cr, servicing every engine about ₹65 cr, this system about
₹24 cr for the 259 test engines. The numbers are assumptions; the ranking is the point.

**Q. Can I see the run?** Open `results/real_run_2026-12-10/dashboard.html`: headline numbers, every
agent's Markdown, every unit's decision (search "u103"), and all figures.
