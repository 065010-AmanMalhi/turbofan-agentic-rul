# State-Aware Agentic Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Replace the per-engine z-score and heuristic RUL with a state-aware pipeline (KNIME modelling, SciPy FFT, Jev-style decisions, four deciding crewAI agents, n8n actions) and prove it with numbers.

**Architecture:** Deterministic analysis lives in `engine/` (pure functions, unit-tested). KNIME produces the turbofan outputs; `reference_python/` reproduces them for a parity check. `decision/` holds the Jev-style client with a rule fallback. `agents/` wraps each analysis stage as a crewAI agent whose LLM reviews the proposed decision; `run_pipeline.py` writes one md per agent into `runs/<timestamp>/` and posts work orders to n8n.

**Tech Stack:** Python 3.11 to 3.13, numpy, pandas, scipy, scikit-learn, requests, pydantic, crewai 1.15, fastapi + uvicorn, Ollama 0.35+, n8n (Docker), KNIME 5.x built-in nodes.

**Spec:** `docs/superpowers/specs/2026-12-08-turbofan-agentic-design.md`

## Global Constraints

- Engine sensors: `sensor_2, 3, 4, 7, 8, 9, 11, 12, 13, 14, 15, 17, 20, 21`.
- RUL cap: 125 cycles. Healthy baseline: `time_in_cycles <= 30` of training engines.
- Health-index flag: mean |z| over the 14 sensors > 3.0.
- Method rule: FFT only if periodicity >= 0.25 and window >= 256 samples, else z-score.
- Decision confidence below 0.70 -> `human_review`.
- Actions: `log_only`, `monitor`, `schedule_maintenance`, `ground_engine`, `human_review`.
- Bearings: 48 kHz drive end, 4096-sample windows, loads 0 to 3 hp = 1797/1772/1750/1730 rpm.
- Run folder: `runs/YYYY-MM-DD_HH-MM-SS/` in local time.
- Every module opens with a docstring (purpose, inputs, outputs); no network call without a timeout.
- Must run with no LLM and no n8n (`--offline`), and say so in every md it writes.

## Review Focus

1. KNIME exports with different column names or cluster numbering: the parity check must match states by cluster centre, not by label.
2. Ollama running but the decision model not pulled: the client must fall back to rules and record the reason, not crash.
3. A sensor whose healthy standard deviation is 0 in some state: z must be 0, never inf or NaN.
4. CWRU `Normal_2.mat` holding two recordings: the loader must pick X099.
5. n8n down or Telegram not configured: the run still completes and the Planner md records the HTTP error.

---

### Task 1: Config, data download and loaders
**Files:** Create `config.py`, `engine/loaders.py`, `tools/prepare_bearing_data.py`; modify `download_data.py`, `.gitignore`; Test `tests/test_loaders.py`
**Produces:** `load_cmapss(fd: str, split: str) -> DataFrame` (26 named columns), `load_rul_truth(fd) -> ndarray`, `load_bearing_windows() -> (X: ndarray[n, 4096], meta: DataFrame[file, label, load, rpm])`
- [x] Test: FD002 train has 53,759 rows and 260 units; bearing meta has 4 loads for `normal`; `Normal_2` windows differ from `Normal_1`.
- [x] Implement; run; commit.

### Task 2: Profiling and method selection
**Files:** `engine/profiling.py`, `engine/strategy.py`; Test `tests/test_profiling.py`
**Produces:** `periodicity_score(x) -> float`, `count_operating_states(ops: DataFrame) -> int`, `select_method(periodicity: float, window: int) -> MethodDecision{method, reason, periodicity, window}`
- [x] Test: sine wave scores > 0.9; linear trend + noise scores < 0.25; FD001 -> 1 state; FD002 -> 6 states; selector returns `fft` only when both conditions hold.
- [x] Implement; run; commit.

### Task 3: State-aware z-score and FFT features
**Files:** rewrite `engine/zscore.py`, `engine/fft.py`, add `engine/states.py`; Test `tests/test_engine.py`
**Produces:** `fit_states(train_ops, k) -> StateModel`, `state_baseline(df, sensors, state_col, healthy_mask) -> DataFrame`, `state_zscores(df, baseline, sensors, state_col) -> DataFrame`, `health_index(z) -> Series`, `fft_features(window, fs) -> dict`
- [x] Test: zero-std sensor gives z = 0; sine at 1 kHz gives dominant frequency 1 kHz within one bin; per-state baseline gives 0% healthy flags on FD002.
- [x] Implement; run; commit.

### Task 4: Reference turbofan model and KNIME parity check
**Files:** `reference_python/turbofan_reference.py`, `tools/compare_knime.py`; Test `tests/test_reference.py`
**Produces:** CSVs `fd002_states.csv`, `fd002_health_index.csv`, `fd002_rul_predictions.csv`, `fd002_metrics.csv` (same schema KNIME writes); `compare(knime_dir, ref_dir) -> ParityReport`
- [x] Test: RMSE on FD002 test < 25; parity passes on identical inputs and fails on a perturbed z.
- [x] Implement; run; commit.

### Task 5: Jev-style decision client
**Files:** `decision/jev_client.py`; Test `tests/test_jev_client.py`
**Produces:** `ask(state, questions) -> Answers`, `noul(...)`, `choice(...)`; on any failure returns rule-based answers with `source="rule_fallback"` and the reason.
- [x] Test against a stub HTTP server: parses choice, noul; bad probabilities rejected; connection refused -> fallback.
- [x] Implement; run; commit.

### Task 6: Run folder and the four agents
**Files:** `agents/run_folder.py`, `agents/llm.py`, `agents/profiler.py`, `agents/selector.py`, `agents/analyst.py`, `agents/planner.py`; Test `tests/test_agents.py`
- [x] Test: offline run writes 00 to 04 md files; Planner sends `human_review` when confidence < 0.70 or the LLM reviewer disagrees.
- [x] Implement; run; commit.

### Task 7: n8n workflows, API trigger and CLI
**Files:** `automation/n8n_action_router.json`, `automation/n8n_run_trigger.json`, `api.py`, `run_pipeline.py`, `docker-compose.yml`; Test `tests/test_pipeline.py`
- [x] Test: workflow JSON has the expected nodes and connections; CLI offline run on FD002 + bearings ends with exit code 0 and a `decisions.json`.
- [x] Implement; run; commit.

### Task 8: Documents and evidence
**Files:** `docs/KNIME_BUILD_GUIDE.md`, `docs/FFT_LINE_BY_LINE.md`, `docs/VIVA_NOTES.md`, `docs/SETUP_GUIDE.md`, `README.md`, `report/final_report.md`
- [x] Every number in the report comes from a file in `results/` (KNIME screenshots and parity report: to add after the college-PC build).
- [x] Code review of the whole branch saved to `docs/superpowers/reviews/`.
