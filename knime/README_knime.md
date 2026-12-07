# KNIME Ingestion & Orchestration Workflow

## Why you're rebuilding this by hand

The `ingestion_workflow.knwf` currently in this folder is **not a valid KNIME
export** — it's a hand-authored skeleton. Inspecting it confirms the actual
bug: the archive only contains `workflow.knime` + `workflowset.meta`; the six
per-node `settings.xml` files that `workflow.knime` references (e.g.
`CSV Reader (#1)/settings.xml`) don't exist anywhere in the zip. KNIME can't
instantiate a node without its settings file, so it fails to load regardless
of version — the "5.3 vs 5.12" message you saw is a symptom, not the root
cause. A `.knwf`'s internal format isn't something that can be reliably
hand-authored outside the app itself, so the fix is to build the 6 nodes
below directly in KNIME 5.12 and use **File → Export KNIME Workflow** to
produce a real one. This should take about 10-15 minutes.

`workflow_template.xml` in this folder is kept as a readable reference for
the intended node graph (not something you import) — the steps below are the
authoritative spec.

## Workflow to build (6 nodes, in order)

Use the **Node Repository** search box (bottom-left panel) to find each one
by the name in bold, drag it onto the canvas, double-click to configure.

### 1. CSV Reader
Search: **CSV Reader** (the "File Handling" one, not the legacy "CSV Reader
(deprecated)").
- **Input location**: browse to `data/raw/train_FD001.txt` (relative to the
  workflow's project root — set that in step 2 below if your checkout path
  differs from a prior machine's).
- **Settings tab → Column delimiter**: switch to "Whitespace" / check
  "Support short data rows" and set delimiter to a regex of one-or-more
  spaces (`\s+`) if the plain delimiter dropdown doesn't offer whitespace
  directly — CMAPSS files are whitespace-separated with a trailing space on
  every line.
- **Has column header**: unchecked (the raw file has no header row).

### 2. Column Rename
Search: **Column Rename**.
- Connect CSV Reader's output port to this node's input.
- Rename the 26 auto-generated columns (`Column1`, `Column2`, ...) to match
  what `run_pipeline.py` expects, in order:
  `unit_number, time_in_cycles, op_setting_1, op_setting_2, op_setting_3,
  sensor_1, sensor_2, ..., sensor_21`
  (26 names total: 2 index columns + 3 operating settings + 21 sensors).

### 3. Group Loop Start
Search: **Group Loop Start**.
- Connect Column Rename's output to this node's input.
- **Group column**: `unit_number` — this is what actually splits the dataset
  into per-engine sensor threads, one loop iteration per unit.

### 4. CSV Writer
Search: **CSV Writer** (File Handling version).
- Connect Group Loop Start's output to this node's input.
- **Output location**: `data/processed/FD001_unit_?.csv` — use a flow
  variable from the loop (e.g. `$${Sunit_number}$$` or whatever KNIME names
  the current group value) in the filename so each iteration writes its own
  file instead of overwriting one file.
- Enable **"Overwrite policy: Overwrite"** so re-running the workflow is
  idempotent.

### 5. Loop End
Search: **Loop End**.
- Connect CSV Writer's output back into this node to close the loop. Use the
  plain "Loop End" (not "Loop End (Column Append)") since each iteration
  writes its own file rather than needing to be recombined into one table.

### 6. External Tool
Search: **External Tool**.
- Connect Loop End's output to this node's input.
- **Executable**: path to your venv's Python, e.g.
  `.venv\Scripts\python.exe` (Windows) or `.venv/bin/python` (macOS/Linux).
- **Arguments**: `run_pipeline.py --dataset FD001 --units 1,2,3`
- **Working directory**: the project root (so `run_pipeline.py`'s relative
  `data/raw` / `data/processed` paths resolve correctly).

## Build, test, export

1. Wire the 6 nodes in the order above (1→2→3→4→5→6).
2. Click **Execute All** (`F7`). Confirm `data/processed/FD001_unit_*.csv`
   files appear, and that `run_pipeline.py` runs at the end without error.
3. **File → Export KNIME Workflow...** → select this workflow → save over
   `knime/ingestion_workflow.knwf`, replacing the broken file.
4. Commit the new `.knwf`. It will now be a genuine KNIME export and should
   open correctly in any 5.x install, including your 5.12.

## Headless / batch execution (optional, once the export above works)

```bat
knime -nosplash -application org.knime.product.KNIME_BATCH_APPLICATION -workflowFile="knime/ingestion_workflow.knwf"
```
