# Sensor Data Agentic Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify the end-to-end Sensor Data Agentic Pipeline integrating KNIME, Python (`scikit-learn` + `SciPy`), a Jev-style typed-probability classifier on local Ollama, CrewAI sequential agents with timestamped Markdown logs, and n8n webhook automation on the NASA CMAPSS dataset.

**Architecture:** KNIME ingests raw CMAPSS files (`FD001`–`FD004`), assigns schema columns, writes cleaned per-thread CSVs to `data/processed/`, and invokes `run_pipeline.py` (which is also CLI-runnable). For each thread, `strategy_selector.py` chooses `zscore`, `fft`, or `both`; `jev_client.py` calls local Ollama with a strict JSON schema for `{normal, degraded, condition_shift}` probabilities; a sequential CrewAI crew (`Analyzer` → `Modeler` → `Action`) reasons over the thread, logs to `logs/<run_timestamp>/<agent>.md`, and triggers n8n via webhook.

**Tech Stack:** Python 3.12.4, KNIME Analytics Platform, Docker Compose (Ollama + n8n), `scikit-learn`, `scipy`, `pandas`, `numpy`, `pydantic`, `requests`, `crewai`, `pytest`.

**Spec:** [design-doc.md](file:///C:/Users/amanm/.gemini/antigravity/brain/d7c8311b-dfa9-422c-9055-2a8f9c448559/design-doc.md)

## Global Constraints

- Project root: `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline`
- Python version: `3.12.4` (Windows host); Docker for `ollama` (`11434`) and `n8n` (`5678`); KNIME Analytics Platform on Windows.
- Every Python module must be modular, have a clear module docstring, and include inline comments; `engine/zscore.py` and `engine/fft.py` must be line-by-line explainable for live defense.
- `jev/jev_client.py` must enforce a strict typed-probability JSON contract (`normal`, `degraded`, `condition_shift` + `confidence` + `predicted_state`) with no free-form prose.
- Every agent (`Analyzer`, `Modeler`, `Action`) must write its full reasoning to `logs/<YYYYMMDD_HHMMSS>/<agent>.md`.
- `run_pipeline.py` defaults to a fast representative/flagged subset (3–5 units) and supports `--all` for full runs.

## Review Focus

1. **Zero-variance sensor columns in CMAPSS** (e.g., constant sensors in `FD001`): `zscore.py` must guard `std == 0` (returning `0.0`, never `NaN`/`Inf`) and `fft.py` must return zeroed spectral power cleanly.
2. **Short thread / short cycle window** (test units with fewer cycles than the rolling window): `zscore.py`, `fft.py`, and `strategy_selector.py` must handle `len(signal) < window` without `ValueError` or empty-slice errors.
3. **Ollama/Jev unreachable or returning invalid probability sums**: `jev_client.py` must validate schema + probability bounds `[0.0, 1.0]` and raise a clear `JevClientError` on malformed/unreachable responses rather than returning prose.
4. **n8n webhook unreachable or returning non-2xx**: `action_agent.py` must record the HTTP status/error in `logs/<run_timestamp>/action.md` and return a structured delivery status without crashing the pipeline.
5. **Missing `data/processed/` or missing unit IDs**: `run_pipeline.py` must validate input paths and unit IDs with explicit `FileNotFoundError` / `ValueError` messages.

---

### Task 1: Project Scaffold, CMAPSS Dataset Copy, Docker Compose, & Test Harness

**Files:**
- Create: `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline\.gitignore`
- Create: `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline\requirements.txt`
- Create: `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline\docker-compose.yml`
- Create: `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline\tests\test_scaffold.py`
- Copy: `C:\Users\amanm\Downloads\CMaps\*` -> `data\raw\`

**Interfaces:**
- Produces: Local project directory, git repo, Python virtual environment `.venv`, `data/raw/` populated with CMAPSS `FD001`–`FD004`, Docker Compose services `ollama` (`11434`) and `n8n` (`5678`).

- [ ] **Step 1: Initialize project directory, git repo, `.gitignore`, `requirements.txt`, and `docker-compose.yml`**

Create `.gitignore` (ignoring `.venv/`, `__pycache__/`, `logs/`, `data/processed/`, `.pytest_cache/`), `requirements.txt` (`numpy`, `pandas`, `scikit-learn`, `scipy`, `pydantic>=2.0`, `requests`, `crewai`, `pytest`), and `docker-compose.yml` exposing `ollama` on `11434:11434` and `n8n` on `5678:5678` with persistent volumes.

- [ ] **Step 2: Copy CMAPSS dataset files into `data/raw/`**

Copy all `.txt` files from `C:\Users\amanm\Downloads\CMaps\` into `data\raw\`.

- [ ] **Step 3: Write failing scaffold verification test in `tests/test_scaffold.py`**

```python
from pathlib import Path

def test_raw_dataset_present():
    raw = Path("data/raw")
    for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt", "train_FD002.txt"):
        assert (raw / name).exists(), f"Missing {name}"
```

- [ ] **Step 4: Create `.venv`, install `requirements.txt`, and run `pytest tests/test_scaffold.py -v`**

Run: `.venv\Scripts\python -m pytest tests/test_scaffold.py -v`
Expected: PASS

- [ ] **Step 5: Start Docker Compose (`docker compose up -d`) and verify `localhost:11434` and `localhost:5678` respond, then commit**

```bash
git add .gitignore requirements.txt docker-compose.yml tests/test_scaffold.py
git commit -m "chore: scaffold project, docker-compose, and dataset verification"
```

---

### Task 2: Timestamped Markdown Logger (`agents/logger.py`)

**Files:**
- Create: `agents/__init__.py`
- Create: `agents/logger.py`
- Test: `tests/test_logger.py`

**Interfaces:**
- Produces:
  - `RunLogger(base_dir: Path | str = "logs", run_timestamp: str | None = None)`
  - `RunLogger.run_dir -> Path`
  - `RunLogger.log(agent_name: str, thread_id: str, section: str, content: str) -> Path`

- [ ] **Step 1: Write failing test in `tests/test_logger.py`**

```python
from pathlib import Path
from agents.logger import RunLogger

def test_logger_creates_timestamped_md_and_appends(tmp_path: Path):
    logger = RunLogger(base_dir=tmp_path, run_timestamp="20261207_010000")
    p1 = logger.log("analyzer", "FD001_unit_1", "Jev Interpretation", "Normal operation.")
    p2 = logger.log("analyzer", "FD001_unit_2", "Jev Interpretation", "Degraded HPC.")
    assert p1 == tmp_path / "20261207_010000" / "analyzer.md"
    assert p1 == p2
    text = p1.read_text(encoding="utf-8")
    assert "FD001_unit_1" in text and "FD001_unit_2" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_logger.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'agents'`

- [ ] **Step 3: Implement `RunLogger` in `agents/logger.py`**

Create `agents/__init__.py` and `agents/logger.py` with `RunLogger` creating `<base_dir>/<YYYYMMDD_HHMMSS>/<agent_name>.md` and appending structured Markdown sections with timestamps.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python -m pytest tests/test_logger.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agents/__init__.py agents/logger.py tests/test_logger.py
git commit -m "feat: add timestamped Markdown RunLogger"
```

---

### Task 3: Explainable Z-Score, FFT, and Strategy Selector (`engine/`)

**Files:**
- Create: `engine/__init__.py`
- Create: `engine/zscore.py`
- Create: `engine/fft.py`
- Create: `engine/strategy_selector.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Produces:
  - `ZScoreResult` (Pydantic model: `max_abs_z: float`, `mean_abs_z: float`, `anomaly_fraction: float`, `flagged_sensors: list[str]`, `per_sensor_max_z: dict[str, float]`)
  - `compute_zscore_features(df: pd.DataFrame, sensor_cols: list[str], window: int = 15, z_threshold: float = 2.5) -> ZScoreResult`
  - `FFTResult` (Pydantic model: `dominant_frequency: float`, `peak_power: float`, `spectral_entropy: float`, `high_freq_ratio: float`, `top_frequencies: list[float]`)
  - `compute_fft_features(signal: np.ndarray, sample_rate: float = 1.0) -> FFTResult`
  - `StrategyDecision` (Pydantic model: `strategy: Literal["zscore", "fft", "both"]`, `rationale: str`, `periodicity_score: float`, `drift_score: float`)
  - `select_strategy(df: pd.DataFrame, sensor_cols: list[str]) -> StrategyDecision`

- [ ] **Step 1: Write failing tests in `tests/test_engine.py` (including Review Focus edge cases)**

```python
import numpy as np
import pandas as pd
from engine.zscore import compute_zscore_features
from engine.fft import compute_fft_features
from engine.strategy_selector import select_strategy

def test_zscore_handles_zero_variance_and_short_thread():
    df = pd.DataFrame({"s1": [5.0, 5.0, 5.0, 5.0], "s2": [1.0, 1.1, 1.0, 8.0]})
    res = compute_zscore_features(df, ["s1", "s2"], window=15)
    assert res.per_sensor_max_z["s1"] == 0.0
    assert np.isfinite(res.max_abs_z)

def test_fft_detects_dominant_frequency_and_handles_constant():
    t = np.arange(64)
    sig = np.sin(2 * np.pi * 0.125 * t)
    res = compute_fft_features(sig, sample_rate=1.0)
    assert abs(res.dominant_frequency - 0.125) < 0.02
    const_res = compute_fft_features(np.ones(4), sample_rate=1.0)
    assert const_res.peak_power == 0.0

def test_strategy_selector_returns_valid_strategy():
    t = np.arange(60)
    df = pd.DataFrame({"s1": np.sin(2 * np.pi * 0.2 * t), "s2": np.linspace(0, 10, 60)})
    decision = select_strategy(df, ["s1", "s2"])
    assert decision.strategy in ("zscore", "fft", "both")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_engine.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'engine'`

- [ ] **Step 3: Implement `engine/zscore.py`, `engine/fft.py`, and `engine/strategy_selector.py`**

Use `sklearn.preprocessing.StandardScaler` / rolling baseline in `zscore.py` (guarding `std == 0` and `len(df) < window`), `scipy.fft.rfft` + `rfftfreq` with mean-centering in `fft.py` (with clear line-by-line comments on every step), and variance/drift vs spectral-ratio heuristics in `strategy_selector.py`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python -m pytest tests/test_engine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add engine/__init__.py engine/zscore.py engine/fft.py engine/strategy_selector.py tests/test_engine.py
git commit -m "feat: add explainable zscore, fft, and strategy_selector modules"
```

---

### Task 4: Jev Typed-Probability Client via Local Ollama (`jev/jev_client.py`)

**Files:**
- Create: `jev/__init__.py`
- Create: `jev/jev_client.py`
- Test: `tests/test_jev_client.py`

**Interfaces:**
- Consumes: `ZScoreResult`, `FFTResult`, `StrategyDecision` (passed as structured dict `state_payload`)
- Produces:
  - `JevClientError(Exception)`
  - `JevDecision` (Pydantic model: `predicted_state: Literal["normal", "degraded", "condition_shift"]`, `confidence: float`, `probabilities: dict[Literal["normal", "degraded", "condition_shift"], float]`, `model: str`)
  - `classify_thread_state(state_payload: dict, model: str = "qwen2.5:3b", base_url: str = "http://localhost:11434", timeout: float = 30.0) -> JevDecision`

- [ ] **Step 1: Write failing tests in `tests/test_jev_client.py` (mocked HTTP + Review Focus validation)**

```python
import pytest
from unittest.mock import patch, MagicMock
from jev.jev_client import classify_thread_state, JevClientError

def test_jev_client_parses_typed_probabilities():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {"content": '{"predicted_state":"degraded","confidence":0.82,"probabilities":{"normal":0.10,"degraded":0.82,"condition_shift":0.08}}'}
    }
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        res = classify_thread_state({"thread_id": "FD001_u1", "max_abs_z": 3.4})
    assert res.predicted_state == "degraded"
    assert abs(sum(res.probabilities.values()) - 1.0) < 1e-3

def test_jev_client_rejects_prose_or_bad_probabilities():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"message": {"content": "The engine looks fine."}}
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        with pytest.raises(JevClientError):
            classify_thread_state({"thread_id": "FD001_u1"})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_jev_client.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'jev'`

- [ ] **Step 3: Implement `jev/jev_client.py`**

Call `POST {base_url}/api/chat` with `stream=False`, `format=<JSON schema>`, `temperature=0.0`, validate `JevDecision` with Pydantic, verify probabilities are in `[0.0, 1.0]` and sum to `1.0 ± 0.05` (normalizing minor float rounding or raising `JevClientError` on invalid JSON/prose/connection errors).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python -m pytest tests/test_jev_client.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add jev/__init__.py jev/jev_client.py tests/test_jev_client.py
git commit -m "feat: add Jev typed-probability client backed by local Ollama"
```

---

### Task 5: CrewAI Sequential Agents (`Analyzer` → `Modeler` → `Action`)

**Files:**
- Create: `agents/analyzer_agent.py`
- Create: `agents/modeler_agent.py`
- Create: `agents/action_agent.py`
- Create: `agents/crew.py`
- Test: `tests/test_crew.py`

**Interfaces:**
- Consumes: `RunLogger`, `JevDecision`, `StrategyDecision`, `ZScoreResult | None`, `FFTResult | None`
- Produces:
  - `CrewRunResult` (Pydantic model: `thread_id: str`, `analyzer_summary: str`, `estimated_rul: float`, `action: Literal["log_only", "flag_review", "trigger_alert"]`, `webhook_status: int | None`, `log_files: list[str]`)
  - `run_thread_crew(thread_id: str, features: dict, jev_decision: JevDecision, logger: RunLogger, n8n_webhook_url: str = "http://localhost:5678/webhook/sensor-action", llm_model: str = "ollama/qwen2.5:3b") -> CrewRunResult`

- [ ] **Step 1: Write failing test in `tests/test_crew.py` (including unreachable n8n Review Focus case)**

```python
from pathlib import Path
from unittest.mock import patch
from agents.logger import RunLogger
from agents.crew import run_thread_crew
from jev.jev_client import JevDecision

def test_crew_logs_all_three_agents_and_handles_n8n_down(tmp_path: Path):
    logger = RunLogger(base_dir=tmp_path, run_timestamp="20261207_020000")
    jev = JevDecision(
        predicted_state="degraded",
        confidence=0.85,
        probabilities={"normal": 0.1, "degraded": 0.85, "condition_shift": 0.05},
        model="qwen2.5:3b",
    )
    with patch("agents.crew.Crew.kickoff", return_value="Mocked crew output"), \
         patch("agents.action_agent.requests.post", side_effect=ConnectionError("n8n down")):
        res = run_thread_crew("FD001_unit_1", {"cycles": 150, "max_abs_z": 3.5}, jev, logger)
    assert res.action in ("log_only", "flag_review", "trigger_alert")
    assert res.webhook_status is None
    for name in ("analyzer.md", "modeler.md", "action.md"):
        assert (tmp_path / "20261207_020000" / name).exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_crew.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `analyzer_agent.py`, `modeler_agent.py`, `action_agent.py`, and `crew.py`**

Define CrewAI `Agent` and `Task` builders using local Ollama LLM (`ollama/<model>`), run sequentially via `Crew(..., process=Process.sequential)`, persist each stage's full reasoning to `logger.log(...)`, compute/update interpretable RUL heuristic in `modeler_agent.py`, and POST the action JSON payload to `n8n_webhook_url` in `action_agent.py` (catching `RequestException` so n8n outages are logged rather than fatal).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python -m pytest tests/test_crew.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agents/analyzer_agent.py agents/modeler_agent.py agents/action_agent.py agents/crew.py tests/test_crew.py
git commit -m "feat: add sequential CrewAI Analyzer, Modeler, and Action agents"
```

---

### Task 6: n8n Automation Workflow (`automation/n8n_workflow.json`) & Live Docker Check

**Files:**
- Create: `automation/n8n_workflow.json`
- Test: `tests/test_n8n_workflow.py`

**Interfaces:**
- Produces: Importable n8n workflow JSON listening on `POST /webhook/sensor-action`, switching on `body.action` (`trigger_alert`, `flag_review`, `log_only`), and returning a JSON acknowledgment.

- [ ] **Step 1: Write failing validation test in `tests/test_n8n_workflow.py`**

```python
import json
from pathlib import Path

def test_n8n_workflow_json_structure():
    data = json.loads(Path("automation/n8n_workflow.json").read_text(encoding="utf-8"))
    node_types = [n["type"] for n in data["nodes"]]
    assert "n8n-nodes-base.webhook" in node_types
    assert "n8n-nodes-base.switch" in node_types
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_n8n_workflow.py -v`
Expected: FAIL with `FileNotFoundError`

- [ ] **Step 3: Create `automation/n8n_workflow.json`**

Build a clean, valid n8n workflow JSON with Webhook (`/webhook/sensor-action`), Switch on `{{$json.body.action}}`, three branch handlers (`trigger_alert`, `flag_review`, `log_only`), and `Respond to Webhook`.

- [ ] **Step 4: Run test to verify it passes, and import/test against live Docker `n8n` if running**

Run: `.venv\Scripts\python -m pytest tests/test_n8n_workflow.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add automation/n8n_workflow.json tests/test_n8n_workflow.py
git commit -m "feat: add importable n8n webhook automation workflow"
```

---

### Task 7: KNIME Ingestion Workflow (`knime/`) & CLI Pipeline (`run_pipeline.py`)

**Files:**
- Create: `knime/ingestion_workflow.knwf`
- Create: `knime/README_knime.md`
- Create: `run_pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: `engine/*`, `jev/jev_client.py`, `agents/crew.py`, `agents/logger.py`
- Produces:
  - `CMAPSS_COLUMNS: list[str]` (26 columns: `unit_number`, `time_in_cycles`, `op_setting_1..3`, `sensor_1..21`)
  - `load_thread_data(dataset: str, units: list[int] | None, all_units: bool, processed_dir: Path, raw_dir: Path) -> dict[str, pd.DataFrame]`
  - `run_pipeline.py` CLI (`--dataset FD001|FD002`, `--units 1,2,3`, `--all`, `--mock-llm` optional flag for offline unit testing)

- [ ] **Step 1: Write failing tests in `tests/test_pipeline.py` (including missing-data Review Focus case)**

```python
import pytest
from pathlib import Path
from run_pipeline import load_thread_data

def test_load_thread_data_raises_on_missing_dataset(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_thread_data("FD999", units=[1], all_units=False, processed_dir=tmp_path, raw_dir=tmp_path)

def test_load_fd001_subset():
    threads = load_thread_data("FD001", units=[1, 2], all_units=False, processed_dir=Path("data/processed"), raw_dir=Path("data/raw"))
    assert "FD001_unit_1" in threads and "FD001_unit_2" in threads
    assert len(threads["FD001_unit_1"].columns) == 26
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python -m pytest tests/test_pipeline.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'run_pipeline'`

- [ ] **Step 3: Implement `run_pipeline.py`, `knime/ingestion_workflow.knwf`, and `knime/README_knime.md`**

Implement `run_pipeline.py` reading cleaned per-thread CSVs from `data/processed/` (falling back to parsing `data/raw/train_<dataset>.txt` if KNIME hasn't exported yet, and raising `FileNotFoundError` if neither exists). Build `knime/ingestion_workflow.knwf` (CSV Reader → Column Rename → Group Loop Start by `unit_number` → CSV Writer to `data/processed/` → External Tool / Python Script invoking `run_pipeline.py`) and document it in `knime/README_knime.md`.

- [ ] **Step 4: Run full test suite**

Run: `.venv\Scripts\python -m pytest -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add knime/ingestion_workflow.knwf knime/README_knime.md run_pipeline.py tests/test_pipeline.py
git commit -m "feat: add KNIME ingestion workflow and run_pipeline CLI"
```

---

### Task 8: End-to-End Verification Run & Moodle Final Report (`report/final_report.md`, `README.md`)

**Files:**
- Create: `README.md`
- Create: `report/final_report.md`

- [ ] **Step 1: Pull lightweight Ollama model (`qwen2.5:3b`) in Docker if not present and verify n8n webhook**

Run: `docker exec -it <ollama_container> ollama pull qwen2.5:3b` (or verify existing model tag via `http://localhost:11434/api/tags`).

- [ ] **Step 2: Run end-to-end pipeline on FD001 (`--units 1,2`) and FD002 (`--units 1,2`)**

Run: `.venv\Scripts\python run_pipeline.py --dataset FD001 --units 1,2` and `.venv\Scripts\python run_pipeline.py --dataset FD002 --units 1,2`
Expected: Timestamped `.md` logs created in `logs/<run_timestamp>/{analyzer,modeler,action}.md` with real Jev probabilities, CrewAI reasoning, and n8n webhook responses.

- [ ] **Step 3: Write `report/final_report.md` and `README.md`**

Include:
1. System Architecture & 6-stage dataflow
2. Dataset selection (`FD001` baseline + `FD002` 6-operating-condition threads)
3. Line-by-line code walkthrough of `engine/zscore.py` and `engine/fft.py`
4. Jev behavioral-contract substitution rationale (local Ollama JSON-schema model vs TypeSafe proprietary weights)
5. Observed outputs from `logs/<run_timestamp>/`

- [ ] **Step 4: Run final `pytest -v` and commit**

```bash
git add README.md report/final_report.md
git commit -m "docs: add README and Moodle final report with line-by-line FFT walkthrough"
```
