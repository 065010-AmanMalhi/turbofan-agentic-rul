# KNIME Ingestion & Orchestration Workflow

This directory contains `ingestion_workflow.knwf` for **KNIME Analytics Platform**.

## Workflow Nodes
1. **CSV Reader**: Reads `data/raw/train_FD001.txt` (whitespace-delimited, no header).
2. **Column Rename / Schema**: Assigns the 26 CMAPSS columns (`unit_number`, `time_in_cycles`, `op_setting_1..3`, `sensor_1..21`).
3. **Group Loop Start** (`unit_number`): Splits the dataset into per-engine sensor threads.
4. **CSV Writer**: Exports each thread to `data/processed/FD001_unit_<unit_number>.csv`.
5. **Loop End**: Closes the per-unit export loop once all threads are written to `data/processed/`.
6. **External Tool / Python Script**: Invokes `.venv\Scripts\python run_pipeline.py --dataset FD001 --units 1,2,3` once ingestion is complete.

## How to Import & Run in KNIME
1. Open **KNIME Analytics Platform** -> `File` -> `Import KNIME Workflow...` -> select `knime/ingestion_workflow.knwf`.
2. Update the workspace root flow variable if your project path differs from `C:\Users\amanm\.gemini\antigravity\scratch\sensor-agentic-pipeline`.
3. Click **Execute All** (`F7`), or run headless via:
   ```bat
   knime -nosplash -application org.knime.product.KNIME_BATCH_APPLICATION -workflowFile="knime/ingestion_workflow.knwf"
   ```
