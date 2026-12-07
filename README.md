# Sensor Data Agentic Pipeline

An explainable, end-to-end agentic predictive-maintenance pipeline built with **KNIME**, **Python (`scikit-learn` + `SciPy`)**, a **Jev-style typed-probability classifier** (via local **Ollama**), **CrewAI** (`Analyzer` → `Modeler` → `Action`), timestamped **Markdown audit logs**, and **n8n** webhook automation on the **NASA CMAPSS** turbofan dataset (`FD001`–`FD004`).

## Project Structure

- `download_data.py` — fetches the NASA CMAPSS dataset into `data/raw/` (via Kaggle or NASA's own mirror); run this once before anything else
- `data/raw/` — NASA CMAPSS dataset files (`train_FD001.txt`–`FD004.txt`, `test_*`, `RUL_*`), populated by `download_data.py`, not committed
- `data/processed/` — Per-thread CSVs exported by KNIME
- `knime/` — `ingestion_workflow.knwf` and [README_knime.md](knime/README_knime.md)
- `engine/` — `zscore.py`, `fft.py`, and `strategy_selector.py`
- `jev/` — `jev_client.py` (strict JSON-schema typed-probability contract via Ollama)
- `agents/` — `logger.py`, `analyzer_agent.py`, `modeler_agent.py`, `action_agent.py`, `crew.py`
- `automation/` — `n8n_workflow.json` (importable n8n webhook router)
- `logs/<YYYYMMDD_HHMMSS>/` — Timestamped `.md` logs for `engine`, `analyzer`, `modeler`, and `action`
- `report/final_report.md` — Moodle submission report & line-by-line FFT/z-score walkthrough

## Quick Start

1. **Start Ollama & n8n (Docker):**
   ```bash
   docker compose up -d
   docker exec -it sensor-ollama ollama pull qwen2.5:3b
   ```
   Import `automation/n8n_workflow.json` into n8n at `http://localhost:5678` and activate it.

2. **Install Python dependencies and fetch the dataset:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python download_data.py --source kaggle   # or: --source nasa (no account needed)
   ```
   This populates `data/raw/train_FD001.txt` … `train_FD004.txt` (plus `test_*`/`RUL_*`), which `run_pipeline.py` and the test suite both expect.

3. **Run via KNIME or CLI:**
   - Open `knime/ingestion_workflow.knwf` in KNIME Analytics Platform and execute, **or**
   - Run directly from CLI:
     ```bash
     python run_pipeline.py --dataset FD001 --units 1,2,3
     python run_pipeline.py --dataset FD002 --units 1,2,3
     ```
   - For offline/smoke testing without Ollama running, pass `--mock-llm`.

4. **Run tests:**
   ```bash
   pytest -v
   ```
