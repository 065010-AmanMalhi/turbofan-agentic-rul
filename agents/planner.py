"""
agents/planner.py
-----------------
Agent 4, Maintenance Planner: decides an action for every unit and makes it happen.

For each unit (test engine or bearing recording):
1. Decision model (Jev-style, choice question) picks one action, with probabilities.
   Units are sent 16 per request (one question per unit) to keep the run fast.
2. Code guard (decision/rules.py): safety override (RUL <= 15 -> ground_engine), low
   confidence (< 0.70) -> human_review, model far from the evidence -> human_review.
3. LLM reviewer reads the fleet summary and may flag units for a person (human_review).
4. Work orders for every action other than log_only are POSTed to the n8n webhook, which
   sends the alert and files the work orders. The HTTP result is written down.

If the decision model is not available the rules decide (source = rule_fallback).
Writes 04_maintenance_planner.md and returns the list of decisions.
"""

import json

import requests

from agents.llm import Review
from config import CONFIDENCE_MIN, HTTP_TIMEOUT, RUL_GROUND, RUL_MONITOR, RUL_SCHEDULE
from decision.jev_client import DecisionClient, DecisionError, choice
from decision.rules import SEVERITY, guard_action, rule_action

ROLE = "Maintenance Planner"
GOAL = "Choose a safe, proportionate maintenance action for every unit and send the work orders."
BACKSTORY = ("Fleet maintenance controller: grounds an engine only when the evidence demands it, "
             "never lets a critical one fly, and asks a person when the evidence is unclear.")

ENGINE_OPTIONS = {
    "log_only": f"healthy: predicted remaining life above {RUL_MONITOR} cycles and health index normal",
    "monitor": f"watch closely: remaining life {RUL_SCHEDULE + 1}-{RUL_MONITOR} cycles, or health index above 3",
    "schedule_maintenance": f"plan a shop visit: remaining life {RUL_GROUND + 1}-{RUL_SCHEDULE} cycles",
    "ground_engine": f"remove from service now: remaining life {RUL_GROUND} cycles or less",
}
BEARING_OPTIONS = {
    "log_only": "healthy: under 10% of vibration windows abnormal",
    "monitor": "watch closely: 10-50% of windows abnormal",
    "schedule_maintenance": "replace the bearing: 50% or more of windows abnormal",
}
BATCH = 16


def bearing_rule(share: float) -> str:
    return "schedule_maintenance" if share >= 0.5 else "monitor" if share >= 0.1 else "log_only"


def _facts(r: dict, row) -> dict:
    if r["kind"] == "turbofan":
        return {"predicted_rul_cycles": round(float(row.rul), 1), "health_index": round(float(row.health_index), 2),
                "health_index_trend_per_cycle": round(float(row.hi_trend), 3), "operating_state": int(row.state)}
    return {"abnormal_window_share": round(float(row.flagged_share), 2), "motor_load_hp": int(row.load)}


def plan(results: dict, client: DecisionClient | None) -> tuple[list, str]:
    decisions, notes = [], []
    for stream, r in results.items():
        options = ENGINE_OPTIONS if r["kind"] == "turbofan" else BEARING_OPTIONS
        rows = list(r["units"].itertuples(index=False))
        answers = {}
        if client is not None:
            for start in range(0, len(rows), BATCH):
                chunk = rows[start:start + BATCH]
                state = {"units": {f"u{row.unit_number}": _facts(r, row) for row in chunk}}
                questions = {f"u{row.unit_number}": choice(
                    f"Choose the maintenance action for unit `units.u{row.unit_number}`.", options)
                    for row in chunk}
                try:
                    answers.update(client.ask(state, questions))
                except DecisionError as exc:
                    notes.append(f"{stream}: decision model not available ({exc}); rules decided")
                    break
        else:
            notes.append(f"{stream}: decision model not used (--offline); rules decided")
        for row in rows:
            uid = f"u{row.unit_number}"
            if r["kind"] == "turbofan":
                rule = rule_action(row.rul, row.health_index)
            else:
                rule = bearing_rule(row.flagged_share)
            ans = answers.get(uid)
            if ans is None:
                proposed, conf, source = rule, 1.0, "rule_fallback"
            else:
                proposed, conf, source = ans.value, ans.confidence, "decision_model"
            if r["kind"] == "turbofan":
                final, guard = guard_action(proposed, conf, row.rul, row.health_index)
            elif conf < CONFIDENCE_MIN:
                final, guard = "human_review", f"confidence {conf:.2f} < {CONFIDENCE_MIN}"
            elif abs(SEVERITY[proposed] - SEVERITY[rule]) >= 2:
                final, guard = "human_review", f"model chose {proposed}, evidence points to {rule}"
            else:
                final, guard = proposed, "accepted"
            d = {"stream": stream, "unit": uid, "proposed": proposed, "confidence": round(conf, 3),
                 "source": source, "final_action": final, "guard": guard, **_facts(r, row)}
            if r["kind"] == "turbofan":
                d["true_rul"] = int(row.true_rul)          # NASA answer key: for evaluation only
            else:
                d["true_label"] = row.label
            decisions.append(d)
    return decisions, "; ".join(notes) or "decision model used for every unit"


def apply_review(decisions: list, review: Review) -> None:
    """Units the LLM reviewer flagged go to a person instead of being acted on automatically."""
    flagged = set(review.flag_units)
    for d in decisions:
        if d["unit"] in flagged and d["final_action"] != "ground_engine":   # never un-ground an engine
            d["final_action"], d["guard"] = "human_review", d["guard"] + "; flagged by LLM reviewer"


def evaluate(decisions: list) -> dict:
    """Score the actions with NASA's true RUL (engines) and the true labels (bearings)."""
    eng = [d for d in decisions if "true_rul" in d]
    brg = [d for d in decisions if "true_label" in d]
    critical = [d for d in eng if d["true_rul"] <= RUL_GROUND]
    acted = ("ground_engine", "schedule_maintenance", "human_review")
    out = {
        "engines_truly_critical": len(critical),
        "critical_grounded": sum(d["final_action"] == "ground_engine" for d in critical),
        "critical_missed": sum(d["final_action"] not in acted for d in critical),
        "grounded_but_truly_over_80": sum(d["final_action"] == "ground_engine" and d["true_rul"] > RUL_MONITOR for d in eng),
    }
    if brg:
        out["faulty_bearings"] = sum(d["true_label"] != "normal" for d in brg)
        out["faulty_bearings_actioned"] = sum(d["true_label"] != "normal" and d["final_action"] != "log_only" for d in brg)
        out["healthy_bearings_actioned"] = sum(d["true_label"] == "normal" and d["final_action"] != "log_only" for d in brg)
    return out


def send_to_n8n(url: str | None, run_id: str, decisions: list) -> dict:
    orders = [d for d in decisions if d["final_action"] != "log_only"]
    counts = {a: sum(d["final_action"] == a for d in decisions) for a in sorted({d["final_action"] for d in decisions})}
    payload = {"run_id": run_id, "counts": counts,
               "work_orders": [{k: v for k, v in d.items() if k not in ("true_rul", "true_label")} for d in orders]}
    if url is None:
        return {"sent": False, "detail": "not sent (--offline)", "payload_orders": len(orders)}
    try:
        resp = requests.post(url, json=payload, timeout=HTTP_TIMEOUT)
        detail = resp.text[:300]
        return {"sent": resp.ok, "status": resp.status_code, "detail": detail, "payload_orders": len(orders)}
    except requests.RequestException as exc:
        return {"sent": False, "detail": f"n8n unreachable at {url}: {exc.__class__.__name__}",
                "payload_orders": len(orders)}


def markdown(decisions: list, model_note: str, review: Review, n8n: dict, scores: dict) -> str:
    by = {}
    for d in decisions:
        by.setdefault(d["stream"], {}).setdefault(d["final_action"], 0)
        by[d["stream"]][d["final_action"]] += 1
    count_rows = "\n".join(f"| {s} | " + " | ".join(str(c.get(a, 0)) for a in
                           ("log_only", "monitor", "schedule_maintenance", "ground_engine", "human_review")) + " |"
                           for s, c in by.items())
    sources = {}
    for d in decisions:
        sources[d["source"]] = sources.get(d["source"], 0) + 1
    changed = [d for d in decisions if d["guard"] != "accepted"]
    urgent = sorted((d for d in decisions if d["final_action"] in ("ground_engine", "human_review")),
                    key=lambda d: d.get("predicted_rul_cycles", 0))[:20]
    urgent_rows = "\n".join(
        f"| {d['stream']} | {d['unit']} | {d['proposed']} ({d['confidence']:.2f}) | **{d['final_action']}** | {d['guard']} |"
        for d in urgent)
    return f"""
## Actions decided

| Stream | log_only | monitor | schedule_maintenance | ground_engine | human_review |
|---|---|---|---|---|---|
{count_rows}

Who proposed: {json.dumps(sources)}. {model_note}.
Code guard changed {len(changed)} of {len(decisions)} proposals (safety overrides and escalations).

## Most urgent units

| Stream | Unit | Proposed (confidence) | Final | Guard |
|---|---|---|---|---|
{urgent_rows}

## How good were the actions? (checked against NASA's true remaining life and the true bearing labels)

{chr(10).join(f'- {k.replace("_", " ")}: **{v}**' for k, v in scores.items())}

## n8n

{'Sent' if n8n.get('sent') else 'Not sent'}: {n8n.get('payload_orders', 0)} work orders. Response: `{n8n.get('detail', '')}`

## Reviewer ({review.source})

{review.explanation}

Units flagged by the reviewer: {', '.join(review.flag_units) or 'none'}.
"""


def evidence_text(decisions: list) -> str:
    lines = [f"{d['stream']} {d['unit']}: {json.dumps({k: d[k] for k in d if k not in ('stream', 'unit', 'true_rul', 'true_label')})}"
             for d in decisions if d["final_action"] != "log_only"][:60]
    return ("Proposed maintenance actions (units not listed are log_only):\n" + "\n".join(lines) +
            "\nFlag any unit whose action does not fit its numbers.")


def units_for_review(decisions: list) -> list:
    return [d["unit"] for d in decisions]

