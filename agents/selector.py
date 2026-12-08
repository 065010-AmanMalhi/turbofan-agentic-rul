"""
agents/selector.py
------------------
Agent 2, Method Selector: decides z-score or FFT for each stream.

1. Decision model (Jev-style, noul question): "Does this signal repeat itself?" -> probability.
2. Code guard: engine/strategy.select_method (periodicity >= 0.25 and window >= 256 -> FFT).
   The guard is a hard rule. If the model's answer disagrees with it, the rule wins and
   the disagreement is written down.
3. LLM reviewer comments on the choices.

Writes 02_method_selector.md. Returns {stream name: decision dict}.
"""

from agents.llm import Review
from decision.jev_client import DecisionClient, DecisionError, noul
from engine.strategy import select_method

ROLE = "Method Selector"
GOAL = "Choose z-score or FFT for each stream, only from measured evidence."
BACKSTORY = ("Signal-processing engineer: uses FFT for signals that repeat (vibration, sound) "
             "and z-scores against a normal baseline for signals that drift.")

QUESTION = noul(
    "The state describes one sensor stream. `periodicity` is the best autocorrelation after the "
    "trend is removed (0 = never repeats, 1 = repeats perfectly; repeating signals score above 0.25). "
    "Does this signal repeat itself over time like a vibration, so that its frequency content "
    "would describe it better than its level?")


def decide(profiles: list, client: DecisionClient | None) -> tuple[dict, str]:
    """Return ({stream: decision}, note about the decision model)."""
    decisions, model_note = {}, "decision model used"
    for p in profiles:
        rule = select_method(p["periodicity"], p["window"])
        entry = {"method": rule.method, "rule_reason": rule.reason, "model_yes": None,
                 "model_method": None, "agreement": "no model answer"}
        if client is not None:
            state = {k: p[k] for k in ("name", "sampling", "window", "periodicity", "periodicity_max")}
            try:
                yes = client.ask(state, {"periodic": QUESTION})["periodic"].value
                entry["model_yes"] = yes
                entry["model_method"] = "fft" if yes >= 0.5 else "zscore"
                entry["agreement"] = ("model and rule agree" if entry["model_method"] == rule.method
                                      else "model disagreed; code guard rule applied")
            except DecisionError as exc:
                model_note = f"decision model not available ({exc}); rule decided alone"
        else:
            model_note = "decision model not used (--offline); rule decided alone"
        decisions[p["name"]] = entry
    return decisions, model_note


def markdown(decisions: dict, model_note: str, review: Review) -> str:
    def p_text(d):
        return "-" if d["model_yes"] is None else f"{d['model_yes']:.2f}"
    rows = "\n".join(
        f"| {name} | **{d['method']}** | {p_text(d)} | {d['agreement']} | {d['rule_reason']} |"
        for name, d in decisions.items())
    return f"""
## Decision

| Stream | Method | Model: P(periodic) | Model vs rule | Reason (code guard) |
|---|---|---|---|---|
{rows}

Decision model: {model_note}.

## Why this matters

- FFT describes a signal by the frequencies it repeats at. That only means something for a
  signal that repeats, such as a bearing vibrating thousands of times a second.
- A turbofan sensor logged once per flight does not repeat; it drifts as the engine wears.
  An FFT of it shows only the trend. The right question is "how far is this reading from
  normal for this operating state?", which is a z-score.

## Reviewer ({review.source})

{review.explanation}
"""


def evidence_text(decisions: dict) -> str:
    return "Method decisions:\n" + "\n".join(
        f"{n}: {d['method']} ({d['rule_reason']}; model P(periodic)={d['model_yes']})" for n, d in decisions.items())
