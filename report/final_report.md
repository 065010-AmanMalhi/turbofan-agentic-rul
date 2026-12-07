# Sensor Data Agentic Pipeline — Final Project Report

**Course Project Report · NASA CMAPSS Turbofan Sensor Analysis**  
**Stack:** KNIME · Python (`scikit-learn`, `SciPy`) · Jev-style Decision Layer (Ollama) · CrewAI · n8n

---

## 1. System Architecture

The pipeline processes multi-thread engine telemetry through six modular stages, with every stage appending its reasoning to a shared timestamped directory `logs/<YYYYMMDD_HHMMSS>/`:

1. **Ingestion & Thread Splitting (`knime/ingestion_workflow.knwf`)**: Reads raw space-delimited CMAPSS files (`data/raw/train_FD001.txt`, `train_FD002.txt`), assigns the 26 schema columns (`unit_number`, `time_in_cycles`, `op_setting_1..3`, `sensor_1..21`), splits by `unit_number` into per-thread CSVs in `data/processed/`, and invokes `run_pipeline.py`.
2. **Strategy Selection (`engine/strategy_selector.py`)**: Inspects each thread's drift (`max_abs_z`) and spectral periodicity (`1 - spectral_entropy` / `high_freq_ratio`) to select `zscore`, `fft`, or `both`.
3. **Feature Extraction (`engine/zscore.py`, `engine/fft.py`)**: Computes baseline-standardized z-scores (`StandardScaler`) and single-sided FFT power spectra (`scipy.fft.rfft`, `rfftfreq`).
4. **Jev Typed-Probability Decision Layer (`jev/jev_client.py`)**: Sends the structured feature state to a local Ollama model constrained via JSON Schema to emit calibrated probabilities over `{"normal", "degraded", "condition_shift"}` with zero free-form prose.
5. **Sequential Agent Crew (`agents/crew.py`)**:
   - **Analyzer (`analyzer_agent.py`)**: Cross-checks Jev probabilities against raw z-score/FFT metrics and operating settings (`op_setting_1..3`), writing to `analyzer.md`.
   - **Modeler (`modeler_agent.py`)**: Updates the Remaining Useful Life (RUL) estimate, writing to `modeler.md`.
   - **Action (`action_agent.py`)**: Maps state + RUL to `log_only`, `flag_review`, or `trigger_alert`, writes to `action.md`, and POSTs the payload to n8n.
6. **Automation (`automation/n8n_workflow.json`)**: n8n Webhook (`/webhook/sensor-action`) routes the action via a Switch node into `CRITICAL_ALERT`, `ENGINEERING_REVIEW`, or `INFO_LOG` responses.

---

## 2. Dataset Selection & Multi-Thread Framing

We selected the **NASA CMAPSS Turbofan Engine Degradation Simulation** dataset (`FD001`–`FD004`):
- **FD001** (1 operating condition, 1 fault mode — HPC degradation): Clean baseline where each `unit_number` is a run-to-failure thread.
- **FD002** (6 operating conditions, 1 fault mode): Directly models the brief's requirement that *different threads or regimes can represent different normal operating states rather than anomalies*. By inspecting `op_setting_1..3` variance alongside sensor z-scores/FFT, the Jev + Analyzer layers distinguish a non-anomalous `condition_shift` from genuine `degraded` health.

---

## 3. Line-by-Line Code Walkthrough (For Live Defense)

### 3.1 Z-Score Module (`engine/zscore.py`)
- `baseline_len = min(len(df), max(window, 1))`: Uses the first `window` (default 15) healthy cycles as the reference baseline, falling back to the full series for short threads.
- `scaler = StandardScaler(); scaler.fit(...)`: Fits mean ($\mu$) and standard deviation ($\sigma$) on the baseline slice using `scikit-learn`.
- `safe_scale = np.where(scaler.scale_ < 1e-12, 1.0, scaler.scale_)`: Prevents division-by-zero on constant CMAPSS sensors (e.g., `sensor_1`, `sensor_5`, `sensor_10`, `sensor_16`, `sensor_18`, `sensor_19` in FD001).
- `z_matrix = (values - scaler.mean_) / safe_scale` and `z_matrix[:, zero_var_mask] = 0.0`: Computes $z = (x - \mu)/\sigma$ across all cycles and clamps zero-variance channels to `0.0`.
- `flagged = [col for col, val in per_sensor_max.items() if val >= z_threshold]`: Flags sensors exceeding `|z| >= 2.5`.

### 3.2 Fast Fourier Transform Module (`engine/fft.py`)
1. `arr = np.asarray(signal, dtype=np.float64).ravel()` — Flattens the sensor series into a 1D `float64` NumPy array of length $N$.
2. `if n < 2: return FFTResult(...)` — Guards degenerate 0- or 1-sample signals that cannot represent an oscillation.
3. `centered = arr - np.mean(arr)` — Subtracts the DC (0 Hz) mean so steady-state sensor offsets do not swamp AC spectral peaks.
4. `if np.allclose(centered, 0.0, atol=1e-12): return FFTResult(...)` — Short-circuits constant signals with zeroed power and entropy.
5. `fft_coeffs = rfft(centered)` — Computes the real-input Fast Fourier Transform via `scipy.fft.rfft`, returning $N//2 + 1$ complex coefficients from `0 Hz` up to the Nyquist frequency (`sample_rate / 2`).
6. `freqs = rfftfreq(n, d=1.0 / sample_rate)` — Maps each FFT bin index to its physical frequency in cycles per sample.
7. `power = (np.abs(fft_coeffs) ** 2) / n` — Computes the power spectrum $|X[k]|^2 / N$.
8. `ac_freqs = freqs[1:]; ac_power = power[1:]` — Drops the 0 Hz DC bin so peak detection focuses strictly on oscillatory components.
9. `peak_idx = int(np.argmax(ac_power))` — Finds `dominant_frequency` and `peak_power`.
10. `prob = ac_power / total_ac_power` & `entropy = -sum(p * log2(p))` — Normalizes the power spectrum into a probability distribution and computes normalized **spectral entropy** (low entropy = sharp periodic tone; high entropy = broadband noise).
11. `high_mask = ac_freqs >= (0.5 * nyquist)` — Computes `high_freq_ratio`, the fraction of oscillatory energy in the upper half of the spectrum.

---

## 4. Jev Decision Layer Rationale

TypeSafe AI's **Jev** models return calibrated class probabilities over structured state inputs rather than conversational prose. Because TypeSafe's weights are proprietary, `jev/jev_client.py` implements the **exact Jev behavioral contract** locally using **Ollama** (`/api/chat` with `format` JSON Schema and `temperature=0.0`), constrained to return only:
```json
{
  "predicted_state": "normal | degraded | condition_shift",
  "confidence": 0.0,
  "probabilities": {"normal": 0.0, "degraded": 0.0, "condition_shift": 0.0}
}
```
This keeps the entire pipeline 100% local, zero-cost, and reproducible for grading while enforcing strict Pydantic validation against prose leakage.
