# Code review: 057ecea..23120da, with responses

**Process:** Superpowers `requesting-code-review`. A separate reviewer agent, which had not seen
the work being built, reviewed the whole branch from the git range against the design and
plan (read-only, own worktree). Findings were handled with `receiving-code-review`: each
was checked against the code or the source before anything changed.

**Reviewer's verdict:** "With fixes". The engine, the reference model and the offline pipeline
are correct, tested and reproducible. To fix: the confidence semantics on the real decision
model, n8n activation without Telegram, and several claims in the docs.

## Strengths noted by the reviewer
- Sound data science: baseline from training cycles ≤ 30 only, model trained on train only
  and scored once on NASA's held-out test engines; true RUL never reaches the decision model,
  the LLM or n8n.
- Zero-standard-deviation handling correct in Python and in the KNIME guide.
- CWRU two-recordings trap handled.
- Fallbacks solid (decision model, LLM, n8n); the "reckless model" guard test.
- Reproducible numbers re-run by the reviewer: RMSE 16.6 / 16.5; 59% vs 0%; 2.5% vs 76.2%;
  46 / 27 / 0; k-Means vs altitude rule 100%.

## Findings and responses

| # | Severity | Finding | Verified? | Response |
|---|---|---|---|---|
| 1 | Important | Ollama's choice `confidence` = 1 − H(p)/ln N, not the top probability; a 0.70 threshold on it would send most engines to a person | Yes, Ollama API docs | **Fixed.** Guard uses the chosen option's probability (`Answer.probability`); Ollama's value kept as `concentration`. New tests cover a 0.90 pick with 0.69 concentration and a missing probability for the pick. |
| 2 | Important | n8n router may not activate with an unconfigured Telegram node | Partly: activation through n8n's own REST API (the UI path) was tested | **Fixed.** Telegram node ships disabled; reply no longer depends on it. Verified in n8n 1.123.104: owner login → activate via REST → webhook filed 149 work orders. Guide explains how to enable it. |
| 3a | Important | "Every agent follows the same four steps" is not true | Yes | **Fixed.** README, report §2.1, viva notes, `agents/__init__.py` now say exactly what drives each agent's decision. Reviewer disagreements are listed in `00_run_summary.md`. |
| 3b | Important | FD002 result compared with an FD001 baseline (60.6) | Yes | **Fixed.** `tools/measure_previous_version.py` measures the previous version on both datasets (capped RMSE: FD002 46.7, FD001 59.0); docs compare like with like. |
| 3c | Important | Numbers not in `results/` (predict-the-mean, actions, previous version) | Yes | **Fixed.** `tools/evaluate.py` now computes predict-the-*training*-mean (44.9 / 41.9) and reads `results/previous_version.json`; `results/sample_run/` holds the run whose action numbers are quoted, labelled with its mode. |
| 3d | Important | Artifacts cited but absent (`.knwf`, parity report, sample run, reviews, test_run.txt) | Yes | **Partly fixed now:** sample run, reviews, test_run.txt added. The `.knwf` and parity report are produced on the college PC (KNIME build guide); the report marks those figures as "to insert". |
| 3e | Important | "Health index about 0.7 when healthy" is wrong (0.81) | Yes, measured 0.81 | **Fixed** to "about 0.8". |
| 3f | Important | "Engines 0.03 to 0.17" vs per-series max 0.35 | Yes | **Fixed.** Docs say the rule uses the stream median (0.10 to 0.15); single series reach 0.35. |
| 3g | Important | "Tests written before code" not visible in history | Yes | **Reworded:** tests were written and seen to fail first within each task, then committed together with the code. |
| 4 | Important | Bearing hold-out is within-recording; CWRU session confound not disclosed | Yes | **Disclosed** in report §8 and viva notes. A by-recording hold-out is not possible: CWRU has one healthy recording per load. |
| 5 | Important | Ports on all interfaces, auto-restart, n8n credentials persist, unpinned images | Yes | **Fixed.** Ports bound to 127.0.0.1, `restart: "no"`, clean exit removes `turbofan_n8n_data`, n8n pinned to 1.123.104. Ollama later pinned to 0.40.21 and the Python base image to 3.12.8, so pulling them on the shared PC cannot change an image another group uses. |
| 6 | Important | KNIME guide: no "attribute sampling" option in RF Learner (Regression); predictor column name; metrics row IDs lost; `knime/` folder missing; health-index tolerance absolute | Yes | **Fixed.** F1 text corrected; F4 sets `predicted_rul` directly (with a fallback renamer); G5 writes row IDs; Part H creates `knime/`; parity uses a 0.1% relative tolerance for the health index. |
| 7 | Important | Setup guide assumes `main` | Yes: the default branch is `feat/sensor-agentic-pipeline` | **Fixed.** Guide clones the default branch, pulls the update bundle into `feat/sensor-agentic-pipeline`, pushes `HEAD`. |
| 8 | Important | Batch 16 / timeout 60 too large for tev1 on CPU | Already fixed in 9c15793 | Batch 4, timeout 300 s; docs updated. |
| m1 | Minor | KNIME outputs trusted without parity | Yes | **Fixed.** Analyst uses `knime_outputs/` only if `results/knime_parity_<fd>.md` says PASS. |
| m2 | Minor | Reference cache never invalidated | Yes | **Fixed.** Reference is recomputed whenever it is used. |
| m3 | Minor | Predict-the-mean used the test mean (oracle) | Yes | **Fixed.** Uses the training-label mean. |
| m4 | Minor | Spec §8 stale (k-Means in KNIME, file names) | Yes | **Fixed.** Addendum at the end of the design records every change. |
| m5 | Minor | `Buffer` in the Code node | Tested | **Kept:** verified working in n8n 1.123.104 with and without task runners. |
| m6 | Minor | `run_id` goes into a file path | Yes | **Fixed.** Sanitised to `[A-Za-z0-9_-]`; test added. |
| m7 | Minor | Python version statements disagree | Yes | **Fixed:** 3.11 to 3.13; tested on 3.12 (Docker) and 3.13. |
| m8 | Minor | Daily schedule on a shared PC | Yes | **Fixed in guide:** leave the schedule workflow inactive; use "Execute workflow". |
| m9 | Minor | `git add -A` commits work-order files | Yes | **Intended:** they are evidence that n8n acted; the guide says so. |

## After the fixes
40 tests pass on Python 3.12 and 3.13 (`results/test_run.txt`).
