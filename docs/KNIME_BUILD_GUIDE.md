# KNIME build guide: `turbofan_health_rul` workflow

This workflow is the project's modelling engine for the turbofan engines. It:

1. finds each reading's operating state,
2. learns what "healthy" looks like in each state,
3. turns every sensor reading into a z-score against its own state,
4. builds a health index,
5. trains a Random Forest to predict remaining useful life (RUL),
6. scores it against NASA's answer key, and
7. exports 5 CSV files that the agents read.

Only built-in KNIME nodes are used. No Python inside KNIME and no extensions.

**Time needed:** about 90 minutes the first time.
**Check when done:** `python tools/compare_knime.py` compares your exports with the Python
reference and prints PASS or FAIL for each part.

---

## How to add and connect a node (read once)

- **Add a node:** type its name in the **Node Repository** search box (left side), then
  drag the node onto the canvas.
- **Connect two nodes:** drag from the small triangle on the right of one node to the
  triangle on the left of the next one.
- **Configure a node:** double-click it, fill in the settings, click **OK** (or **Apply**,
  then close).
- **Run everything:** press **Shift + F7** (Execute all). Green light = done, red = error.
- **Name a node:** double-click the text under the node, then type the name given in
  this guide. This makes the workflow readable in the viva.

**Paths:** wherever this guide says `<PROJECT>`, use the folder you cloned the repo into,
for example `C:\turbofan\turbofan-agentic-rul`.

---

## Part A: Read the data (3 nodes)

| # | Node | Name it | Settings |
|---|---|---|---|
| A1 | **CSV Reader** | `Read train` | File: `<PROJECT>\data\csv\train_FD002.csv`. Leave everything else default (comma delimiter, first row is the header). |
| A2 | **CSV Reader** | `Read test` | File: `<PROJECT>\data\csv\test_FD002.csv` |
| A3 | **CSV Reader** | `Read RUL truth` | File: `<PROJECT>\data\csv\rul_FD002.csv` |

Run them. Right-click A1, open its output table, and check: **53,759 rows**, 26 columns.

## Part B: Find the operating state (4 nodes)

FD002 engines fly in 6 conditions. The altitude setting (`op_setting_1`) is always within
0.008 of 0, 10, 20, 25, 35 or 42, so rounding it gives the state. (The Python Profiler
agent finds the same 6 states independently with k-Means; it agrees on 100% of rows.)

| # | Node | Name it | Connect from | Settings |
|---|---|---|---|---|
| B1 | **Math Formula** | `State (train)` | A1 | Expression: `abs(round($op_setting_1$))` · **Append column** `state` · tick **Convert to Int** |
| B2 | **Math Formula** | `State (test)` | A2 | Same as B1 (copy B1 with Ctrl+C / Ctrl+V and connect A2) |
| B3 | **Constant Value Column** | `Mark train` | B1 | New column `split`, type String, value `train` |
| B4 | **Constant Value Column** | `Mark test` | B2 | New column `split`, type String, value `test` |

## Part C: Healthy baseline per state (4 nodes)

| # | Node | Name it | Connect from | Settings |
|---|---|---|---|---|
| C1 | **Row Filter** | `Healthy cycles (first 30)` | B1 | Keep rows where `time_in_cycles` **is less than or equal** `30` (older Row Filter: "use range checking", upper bound 30). |
| C2 | **Unpivot** | `Sensors to rows (healthy)` | C1 | **Value columns** (include exactly these 14): `sensor_2, sensor_3, sensor_4, sensor_7, sensor_8, sensor_9, sensor_11, sensor_12, sensor_13, sensor_14, sensor_15, sensor_17, sensor_20, sensor_21`. **Retained columns:** `state` only. |
| C3 | **GroupBy** | `Mean and std per state and sensor` | C2 | **Groups:** `state`, `ColumnNames`. **Manual aggregation:** add `ColumnValues` with **Mean**, and `ColumnValues` again with **Standard deviation**. Column naming: **Aggregation method (column name)**. |
| C4 | **Column Renamer** | `Name baseline columns` | C3 | `ColumnNames` → `sensor`, `Mean(ColumnValues)` → `mean`, `Standard deviation(ColumnValues)` → `std` |

Check C4's output: **84 rows** (6 states × 14 sensors), columns `state, sensor, mean, std`.

## Part D: z-scores and health index for every reading (8 nodes)

Train and test go through the same steps together, so the z-score logic is built once.

| # | Node | Name it | Connect from | Settings |
|---|---|---|---|---|
| D1 | **Concatenate** | `Train + test` | B3 (top port), B4 (bottom port) | Tick **Append suffix** for duplicate RowIDs. |
| D2 | **Unpivot** | `Sensors to rows (all)` | D1 | **Value columns:** the same 14 sensors as C2. **Retained columns:** `split`, `unit_number`, `time_in_cycles`, `state`. |
| D3 | **Joiner** | `Attach baseline` | D2 (top), C4 (bottom) | **Join columns:** `state` = `state` AND `ColumnNames` = `sensor` (match **all** conditions). Inner join. From the bottom table include only `mean` and `std`. |
| D4 | **Math Formula** | `z-score` | D3 | Expression: `if($std$ > 0, ($ColumnValues$ - $mean$) / $std$, 0)` · Append column `z` |
| D5 | **Math Formula** | `abs(z)` | D4 | Expression: `abs($z$)` · Append column `abs_z` |
| D6 | **GroupBy** | `Health index` | D5 | **Groups:** `split`, `unit_number`, `time_in_cycles`, `state`. **Manual aggregation:** `abs_z` with **Mean**. Column naming: **Keep original name(s)**. |
| D7 | **Pivot** | `z back to columns` | D5 | **Groups:** `split`, `unit_number`, `time_in_cycles`, `state`. **Pivots:** `ColumnNames`. **Manual aggregation:** `z` with **First**. Column name option: **Pivot name** (columns become `sensor_2`, `sensor_3`, ...). |
| D8 | **Joiner** | `Features + health index` | D7 (top), D6 (bottom) | Join on `split`, `unit_number`, `time_in_cycles` (all three). From the bottom include only `abs_z`. Then add a **Column Renamer** after it (name it `Rename health index`): `abs_z` → `health_index`. |

Check: the D8 / renamer output has 53,759 + 33,991 = **87,750 rows**, the 14 sensor columns
(now z-scores) and `health_index`.

If D7 names columns like `sensor_2+z`, open D7 and change the column-name option to
**Pivot name**.

## Part E: Split train and test, build the training label (5 nodes)

| # | Node | Name it | Connect from | Settings |
|---|---|---|---|---|
| E1 | **Row Splitter** | `Train / test` | the renamer after D8 | Condition: `split` **equals** `train`. Top output = train rows, bottom = test rows. (In older KNIME: **Row Splitter** with "use pattern matching", pattern `train`.) |
| E2 | **GroupBy** | `Last cycle per engine (train)` | E1 top | **Groups:** `unit_number`. **Aggregation:** `time_in_cycles` with **Maximum**, naming **Keep original name(s)**. |
| E3 | **Column Renamer** | `max_cycle` | E2 | `time_in_cycles` → `max_cycle` |
| E4 | **Joiner** | `Attach max cycle` | E1 top (top), E3 (bottom) | Join on `unit_number`. Include `max_cycle` from the bottom. |
| E5 | **Math Formula** | `RUL label (cap 125)` | E4 | Expression: `min($max_cycle$ - $time_in_cycles$, 125)` · Append column `RUL` |

## Part F: Train and test the Random Forest (7 nodes)

| # | Node | Name it | Connect from | Settings |
|---|---|---|---|---|
| F1 | **Random Forest Learner (Regression)** | `Train RUL model` | E5 | **Target column:** `RUL`. **Attribute selection: include only** the 14 sensor columns and `time_in_cycles` (exclude `unit_number`, `state`, `split`, `max_cycle`, `health_index`, `RUL`). **Number of models:** `200`. Tick **Use static random seed** and type `42`. Leave everything else at its default (this node already picks a square-root share of the columns for each split, the same as the Python reference). |
| F2 | **GroupBy** | `Last cycle per engine (test)` | E1 bottom | Same as E2 (group `unit_number`, max `time_in_cycles`, keep original name). |
| F3 | **Joiner** | `Keep last cycle (test)` | E1 bottom (top), F2 (bottom) | Join on `unit_number` = `unit_number` AND `time_in_cycles` = `time_in_cycles`. Inner join. |
| F4 | **Random Forest Predictor (Regression)** | `Predict RUL` | F1 (model port, square) and F3 (data) | Tick **Change prediction column name** and type `predicted_rul`. Leave the rest default. |
| F5 | **Joiner** | `Attach true RUL` | F4 (top), A3 (bottom) | Join on `unit_number`. Include `true_rul` from the bottom. |
| F6 | **Math Formula** | `Capped truth` | F5 | Expression: `min($true_rul$, 125)` · Append column `true_rul_capped` |
| F7 | **Numeric Scorer** | `Accuracy (RMSE)` | F6 | Reference column `true_rul_capped`, predicted column `predicted_rul`. |

If F4 has no "Change prediction column name" box, add a **Column Renamer** after F6 that renames
the prediction column (whatever it is called, e.g. `Prediction (RUL)`) to `predicted_rul`.

Open F7's output: the RMSE should be about **15 to 19** (the Python reference gets 16.6).

## Part G: Export for the agents (5 writers + 3 column filters)

Create the folder `<PROJECT>\knime_outputs` first (in File Explorer, right-click → New → Folder).
For every **CSV Writer**: tick **Write column header**, leave "write row ID" **unticked**
(except G5, see below), and set "if file exists" to **overwrite**.

| # | Node | Connect from | Keep columns (Column Filter before the writer) | File |
|---|---|---|---|---|
| G1 | **CSV Writer** | C4 | (all four: state, sensor, mean, std) | `<PROJECT>\knime_outputs\fd002_baseline.csv` |
| G2 | **Column Filter** + **CSV Writer** | E1 top | `unit_number, time_in_cycles, state, health_index` | `...\fd002_train_health.csv` |
| G3 | **Column Filter** + **CSV Writer** | E1 bottom | `unit_number, time_in_cycles, state, health_index` | `...\fd002_test_health.csv` |
| G4 | **Column Filter** + **CSV Writer** | F6 | `unit_number, time_in_cycles, state, health_index, predicted_rul, true_rul, true_rul_capped` | `...\fd002_test_predictions.csv` |
| G5 | **CSV Writer** | F7 | (all) · **tick "write row ID"** here: the metric names (R², RMSE, ...) are the row IDs | `...\fd002_metrics.csv` |

Press **Shift + F7** to run everything. All nodes should be green.

## Part H: Tidy, save and export

1. Add **annotations** (right-click on the canvas → New workflow annotation) around each
   part with its title: "A Read data", "B Operating state", "C Healthy baseline per state",
   "D z-scores and health index", "E Training label", "F Random Forest RUL", "G Export".
2. Save (Ctrl+S).
3. Create the folder `<PROJECT>\knime` (File Explorer → right-click → New → Folder).
   Then **File → Export KNIME Workflow...** → choose this workflow → tick **Exclude data**
   (keeps the file small) → save as `<PROJECT>\knime\turbofan_health_rul.knwf`.
4. Take screenshots of the whole workflow and of F7's RMSE output, and save them into
   `<PROJECT>\docs\screenshots\` (the report uses them).

## Part I: Check it

In the project folder (Command Prompt, with the project's Python ready):

```
python reference_python/turbofan_reference.py --dataset FD002
python tools/compare_knime.py --dataset FD002
```

Every line should say **PASS**. The result is saved to `results/knime_parity_fd002.md`.
If something says FAIL, send the output to Claude; the message names the exact table and column.

---

### What each part means (for the viva)

- **B:** a state is a flight condition. Two engines at different altitudes read different
  sensor values even when both are healthy.
- **Standard deviation:** KNIME's GroupBy "Standard deviation" is the sample version
  (divide by n − 1), the same as pandas. The parity check allows 0.1% difference.
- **C:** "healthy" = the first 30 cycles of every training engine (engines start healthy).
  A mean and standard deviation are learned for each state and sensor pair (84 pairs).
- **D:** z = (reading − healthy mean of its state) / healthy std of its state. The health
  index is the average |z| over the 14 sensors: about 0.8 when healthy, rising above 3 near failure.
- **E:** the training answer is "cycles left until this engine failed", capped at 125,
  because early in life the remaining life cannot be told apart from new.
- **F:** a Random Forest of 200 regression trees learns RUL from the 14 z-scores and the
  cycle count. It is tested only on NASA's separate test engines, which it never saw.
