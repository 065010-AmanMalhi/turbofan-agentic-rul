"""
run_pipeline.py
---------------
Runs the whole agentic pipeline once and writes everything to runs/YYYY-MM-DD_HH-MM-SS/:

  00_run_summary.md          what happened, in one page
  01_sensor_profiler.md      Agent 1: what the data looks like
  02_method_selector.md      Agent 2: z-score or FFT, and why
  03_prognostics_analyst.md  Agent 3: health states, remaining life, accuracy (+ charts)
  04_maintenance_planner.md  Agent 4: actions, guard decisions, n8n result
  decisions.json             every unit's decision, machine-readable

Usage
  python run_pipeline.py                 full run: decision model + LLM reviews + n8n
  python run_pipeline.py --offline       no Ollama, no n8n: rules decide, nothing is sent
  python run_pipeline.py --no-llm        decision model and n8n, but skip LLM reviews (faster)

It can also be started from n8n through api.py (POST /run).
"""

import argparse
import sys
import time
from pathlib import Path

from agents import analyst, planner, profiler, selector
from agents.llm import offline_review, review
from agents.run_folder import RunFolder
from config import DECISION_MODEL, N8N_ACTION_WEBHOOK, OLLAMA_URL, RUNS_DIR
from decision.jev_client import DecisionClient


def _review(agent_module, evidence: str, use_llm: bool, units=()):
    if not use_llm:
        return offline_review("LLM reviews switched off for this run")
    return review(agent_module.ROLE, agent_module.GOAL, agent_module.BACKSTORY, evidence, units)


def run(offline: bool = False, use_llm: bool = True, runs_dir: Path = RUNS_DIR,
        n8n_url: str | None = N8N_ACTION_WEBHOOK, log=print) -> Path:
    started = time.time()
    folder = RunFolder(runs_dir)
    use_llm = use_llm and not offline
    client = None if offline else DecisionClient(OLLAMA_URL, DECISION_MODEL)
    log(f"run folder: {folder.path}")

    # ---- Agent 1: Sensor Profiler
    log("1/4 Sensor Profiler: measuring the streams ...")
    profiles = [profiler.profile_turbofan("FD002"), profiler.profile_turbofan("FD001"), profiler.profile_bearings()]
    rev1 = _review(profiler, profiler.evidence_text(profiles), use_llm)
    folder.write_md("01_sensor_profiler.md", "Agent 1 - Sensor Profiler", profiler.markdown(profiles, rev1))

    # ---- Agent 2: Method Selector
    log("2/4 Method Selector: z-score or FFT ...")
    methods, model_note = selector.decide(profiles, client)
    rev2 = _review(selector, selector.evidence_text(methods), use_llm)
    folder.write_md("02_method_selector.md", "Agent 2 - Method Selector", selector.markdown(methods, model_note, rev2))

    # ---- Agent 3: Prognostics Analyst (runs the branch the Selector chose for each stream)
    log("3/4 Prognostics Analyst: running the chosen analysis ...")
    results = {}
    for p in profiles:
        method = methods[p["name"]]["method"]
        if p["kind"] == "turbofan" and method == "zscore":
            results[p["name"]] = analyst.analyse_turbofan(p["dataset"], folder.path)
        elif p["kind"] == "bearing" and method == "fft":
            results[p["name"]] = analyst.analyse_bearing_stream(folder.path)
        else:
            log(f"   {p['name']}: method {method} has no analysis branch for this data; stream skipped")
    rev3 = _review(analyst, analyst.evidence_text(results), use_llm)
    folder.write_md("03_prognostics_analyst.md", "Agent 3 - Prognostics Analyst", analyst.markdown(results, rev3))

    # ---- Agent 4: Maintenance Planner (acts on the main engine fleet FD002 and the bearings;
    #      FD001 is analysed as the single-state contrast only)
    log("4/4 Maintenance Planner: deciding actions ...")
    to_plan = {k: v for k, v in results.items() if k != "turbofan_FD001"}
    decisions, plan_note = planner.plan(to_plan, client)
    rev4 = _review(planner, planner.evidence_text(decisions), use_llm, planner.units_for_review(decisions))
    planner.apply_review(decisions, rev4)
    scores = planner.evaluate(decisions)
    n8n = planner.send_to_n8n(None if offline else n8n_url, folder.id, decisions)
    folder.write_md("04_maintenance_planner.md", "Agent 4 - Maintenance Planner",
                    planner.markdown(decisions, plan_note, rev4, n8n, scores))
    folder.write_json("decisions.json", {"run_id": folder.id, "scores": scores, "n8n": n8n, "decisions": decisions})

    # ---- summary
    fd2 = results.get("turbofan_FD002", {}).get("metrics", {})
    mode = "offline (rules only, nothing sent)" if offline else ("full" if use_llm else "no LLM reviews")
    reviews = {"Profiler": rev1, "Selector": rev2, "Analyst": rev3, "Planner": rev4}
    disagreed = [f"{k} ({v.explanation[:150]})" for k, v in reviews.items() if v.source == "llm" and not v.agree]
    folder.write_md("00_run_summary.md", "Run summary", f"""
- Mode: **{mode}**; decision model `{DECISION_MODEL}` at {OLLAMA_URL}
- Methods chosen: {', '.join(f"{n} -> **{d['method']}**" for n, d in methods.items())}
- FD002 remaining-life error (RMSE, capped): **{fd2.get('rmse_capped', float('nan')):.1f} cycles** on {fd2.get('engines', 0)} test engines
- Truly critical engines (true RUL <= 15): {scores.get('engines_truly_critical')}; grounded: {scores.get('critical_grounded')}; missed: {scores.get('critical_missed')}
- Faulty bearings actioned: {scores.get('faulty_bearings_actioned')} of {scores.get('faulty_bearings')}; healthy bearings actioned: {scores.get('healthy_bearings_actioned')}
- n8n: {n8n.get('detail', '')[:160] if not n8n.get('sent') else 'sent: ' + n8n.get('detail', '')[:150]}
- LLM reviews: {', '.join(f'{k}: {v.source}' for k, v in reviews.items())}
- Reviewers who disagreed (a person should read their md): {'; '.join(disagreed) or 'none'}
- Duration: {time.time() - started:.0f} s

Files: 01_sensor_profiler.md, 02_method_selector.md, 03_prognostics_analyst.md,
04_maintenance_planner.md, decisions.json, charts (*.png).
""")
    log(f"done in {time.time() - started:.0f} s -> {folder.path}")
    return folder.path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the state-aware agentic pipeline once.")
    parser.add_argument("--offline", action="store_true", help="no Ollama, no n8n; rules decide")
    parser.add_argument("--no-llm", action="store_true", help="skip the LLM reviews")
    args = parser.parse_args()
    run(offline=args.offline, use_llm=not args.no_llm)
    sys.exit(0)
