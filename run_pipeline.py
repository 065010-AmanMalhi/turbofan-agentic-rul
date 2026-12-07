"""CLI entrypoint for the Sensor Data Agentic Pipeline (post-KNIME or raw CMAPSS)."""

from __future__ import annotations

import os

# Guard against OpenBLAS thread-pool memory exhaustion when Docker/WSL2 are active on Windows.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import argparse
from pathlib import Path

import pandas as pd

from agents.crew import CrewRunResult, run_thread_crew
from agents.logger import RunLogger
from engine.fft import compute_fft_features
from engine.strategy_selector import select_strategy
from engine.zscore import compute_zscore_features
from jev.jev_client import JevDecision, classify_thread_state

# Standard 26-column schema for NASA CMAPSS datasets (FD001-FD004).
CMAPSS_COLUMNS: list[str] = (
    ["unit_number", "time_in_cycles"]
    + [f"op_setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)
SENSOR_COLUMNS: list[str] = [f"sensor_{i}" for i in range(1, 22)]
OP_COLUMNS: list[str] = [f"op_setting_{i}" for i in range(1, 4)]


def load_thread_data(
    dataset: str,
    units: list[int] | None,
    all_units: bool,
    processed_dir: Path = Path("data/processed"),
    raw_dir: Path = Path("data/raw"),
) -> dict[str, pd.DataFrame]:
    """Load per-thread CMAPSS DataFrames from ``data/processed/`` or ``data/raw/``.

    KNIME exports per-unit CSVs into ``data/processed/<dataset>_unit_<id>.csv``.
    If those CSVs are not yet present, falls back to parsing ``data/raw/train_<dataset>.txt``.
    Raises ``FileNotFoundError`` if neither source exists and ``ValueError`` if requested
    unit IDs are missing.
    """
    processed_files = sorted(processed_dir.glob(f"{dataset}_unit_*.csv")) if processed_dir.exists() else []
    threads: dict[str, pd.DataFrame] = {}

    if processed_files:
        for csv_path in processed_files:
            df = pd.read_csv(csv_path)
            if df.empty or "unit_number" not in df.columns:
                continue
            unit_id = int(df["unit_number"].iloc[0])
            if all_units or (units is None) or (unit_id in units):
                threads[f"{dataset}_unit_{unit_id}"] = df
        if units is not None and not all_units:
            loaded_units = {int(df["unit_number"].iloc[0]) for df in threads.values()}
            missing = [u for u in units if u not in loaded_units]
            if missing:
                raise ValueError(f"Requested unit(s) {missing} not found in {processed_dir}.")
    else:
        raw_file = raw_dir / f"train_{dataset}.txt"
        if not raw_file.exists():
            raise FileNotFoundError(
                f"Neither processed CSVs in {processed_dir} nor raw file {raw_file} exist."
            )
        raw_df = pd.read_csv(raw_file, sep=r"\s+", header=None, names=CMAPSS_COLUMNS)
        available = sorted(raw_df["unit_number"].unique().tolist())
        target_units = available if (all_units or units is None) else units
        missing = [u for u in target_units if u not in available]
        if missing:
            raise ValueError(f"Requested unit(s) {missing} not found in {raw_file}.")
        for unit_id in target_units:
            unit_df = raw_df[raw_df["unit_number"] == unit_id].reset_index(drop=True)
            threads[f"{dataset}_unit_{unit_id}"] = unit_df

    if not threads:
        raise ValueError(f"No matching threads found for dataset={dataset}, units={units}.")
    return threads


def _mock_jev_decision(features: dict) -> JevDecision:
    """Deterministic Jev fallback used only when ``--mock-llm`` is explicitly passed."""
    max_z = float(features.get("max_abs_z", 0.0))
    op_std = float(features.get("op_setting_std", 0.0))
    if op_std > 0.5 and max_z < 3.0:
        return JevDecision(
            predicted_state="condition_shift",
            confidence=0.81,
            probabilities={"normal": 0.12, "degraded": 0.07, "condition_shift": 0.81},
            model="mock-jev",
        )
    if max_z >= 2.5:
        return JevDecision(
            predicted_state="degraded",
            confidence=0.84,
            probabilities={"normal": 0.08, "degraded": 0.84, "condition_shift": 0.08},
            model="mock-jev",
        )
    return JevDecision(
        predicted_state="normal",
        confidence=0.88,
        probabilities={"normal": 0.88, "degraded": 0.07, "condition_shift": 0.05},
        model="mock-jev",
    )


def run_pipeline(
    dataset: str = "FD001",
    units: list[int] | None = None,
    all_units: bool = False,
    model: str = "qwen2.5:3b",
    ollama_url: str = "http://localhost:11434",
    n8n_url: str = "http://localhost:5678/webhook/sensor-action",
    mock_llm: bool = False,
) -> list[CrewRunResult]:
    """Execute strategy selection, z-score/FFT, Jev, CrewAI, and n8n across threads."""
    target_units = None if all_units else (units if units is not None else [1, 2, 3])
    threads = load_thread_data(dataset, units=target_units, all_units=all_units)
    logger = RunLogger(base_dir="logs")
    results: list[CrewRunResult] = []

    for thread_id, df in threads.items():
        strategy = select_strategy(df, SENSOR_COLUMNS)
        z_res = compute_zscore_features(df, SENSOR_COLUMNS) if strategy.strategy in ("zscore", "both") else None

        # Run FFT on the highest-variance sensor when FFT or both is selected.
        variances = df[SENSOR_COLUMNS].var(numeric_only=True).fillna(0.0)
        top_sensor = str(variances.idxmax())
        fft_res = (
            compute_fft_features(df[top_sensor].to_numpy(dtype=float))
            if strategy.strategy in ("fft", "both")
            else None
        )

        op_std = float(df[OP_COLUMNS].std(numeric_only=True).max())
        state_payload = {
            "thread_id": thread_id,
            "cycles": int(len(df)),
            "strategy": strategy.strategy,
            "op_setting_std": round(op_std, 4),
            "max_abs_z": round(z_res.max_abs_z, 3) if z_res else 0.0,
            "flagged_sensors": z_res.flagged_sensors[:5] if z_res else [],
            "dominant_frequency": round(fft_res.dominant_frequency, 4) if fft_res else 0.0,
            "spectral_entropy": round(fft_res.spectral_entropy, 4) if fft_res else 0.0,
        }

        logger.log(
            "engine",
            thread_id,
            "Strategy & Feature Extraction",
            f"**Selected Strategy:** `{strategy.strategy}`\n**Rationale:** {strategy.rationale}\n\n"
            f"**Feature Summary:** `{state_payload}`",
        )

        jev_decision = (
            _mock_jev_decision(state_payload)
            if mock_llm
            else classify_thread_state(state_payload, model=model, base_url=ollama_url)
        )

        if mock_llm:
            from unittest.mock import patch

            with patch("agents.crew.Crew.kickoff", return_value=f"Mocked CrewAI reasoning for {thread_id}"):
                res = run_thread_crew(
                    thread_id=thread_id,
                    features=state_payload,
                    jev_decision=jev_decision,
                    logger=logger,
                    n8n_webhook_url=n8n_url,
                    llm_model=f"ollama/{model}",
                    ollama_base_url=ollama_url,
                )
        else:
            res = run_thread_crew(
                thread_id=thread_id,
                features=state_payload,
                jev_decision=jev_decision,
                logger=logger,
                n8n_webhook_url=n8n_url,
                llm_model=f"ollama/{model}",
                ollama_base_url=ollama_url,
            )
        results.append(res)

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Sensor Data Agentic Pipeline")
    parser.add_argument("--dataset", default="FD001", choices=["FD001", "FD002", "FD003", "FD004"])
    parser.add_argument("--units", default="1,2,3", help="Comma-separated unit IDs (default: 1,2,3)")
    parser.add_argument("--all", action="store_true", help="Run all units in the dataset")
    parser.add_argument("--model", default="qwen2.5:3b", help="Local Ollama model tag")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--n8n-url", default="http://localhost:5678/webhook/sensor-action")
    parser.add_argument("--mock-llm", action="store_true", help="Use deterministic mock instead of Ollama")
    args = parser.parse_args()

    units = [int(u.strip()) for u in args.units.split(",") if u.strip()]
    results = run_pipeline(
        dataset=args.dataset,
        units=units,
        all_units=args.all,
        model=args.model,
        ollama_url=args.ollama_url,
        n8n_url=args.n8n_url,
        mock_llm=args.mock_llm,
    )
    for r in results:
        print(f"[{r.thread_id}] RUL={r.estimated_rul} | action={r.action} | n8n={r.webhook_status}")


if __name__ == "__main__":
    main()
