"""
decision/jev_client.py
----------------------
Client for Jev-style decision models served by Ollama at POST <OLLAMA_URL>/v1/systemone.

What a Jev-style model does: it does not write text. It reads a "state" (facts, as text
or JSON) and answers typed questions, returning probabilities:
  - noul   : a yes/no question  -> probability that the answer is yes (0..1)
  - choice : pick one option    -> the chosen option, a probability for every option,
                                   and a confidence
TypeSafe's own Jev is a closed, hosted model; Ollama (0.35+) serves open decision models
with the same API (`tev1`, `tev1:0.8b`, `nimble`).

Request  : {"model": ..., "state": <text or JSON>, "questions": {name: {type, instructions[, criteria]}}}
Response : {"answers": {name: {"type": "choice", "choice", "probabilities", "confidence"}
                               | {"type": "noul", "noul"}}, "usage": {...}}

Two numbers come back with a choice, and they mean different things:
  - probabilities[option]: how likely the model thinks each option is. The guard uses the
    chosen option's probability (Answer.probability) against the 0.70 threshold.
  - confidence: Ollama defines it as 1 - H(p)/ln(N), how concentrated the whole distribution
    is (0 = uniform). With 4 options a 0.90 top probability gives only about 0.69, so it is
    recorded (Answer.concentration) but not used as the threshold.

Every answer is checked (right type, option was offered, probabilities in 0..1 and
summing to about 1). Anything wrong raises DecisionError; the calling agent then uses
the rules in decision/rules.py and writes that it did so.

Functions / classes
- noul(instructions), choice(instructions, criteria)  -> question dicts
- DecisionClient(base_url, model, timeout).ask(state, questions) -> {name: Answer}
"""

from dataclasses import dataclass, field

import requests

from config import DECISION_MODEL, HTTP_TIMEOUT, OLLAMA_URL


class DecisionError(Exception):
    """The decision model could not give a valid answer (down, missing, or malformed)."""


@dataclass
class Answer:
    type: str                         # "noul" or "choice"
    value: object                     # probability of "yes" (noul) or chosen option (choice)
    probability: float                # probability of the answer given (used by the guard)
    concentration: float = 0.0        # Ollama's "confidence" = 1 - entropy/ln(N) (recorded only)
    probabilities: dict = field(default_factory=dict)
    source: str = "decision_model"


def noul(instructions: str) -> dict:
    return {"type": "noul", "instructions": instructions}


def choice(instructions: str, criteria: dict) -> dict:
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def _prob(x, what: str) -> float:
    try:
        p = float(x)
    except (TypeError, ValueError):
        raise DecisionError(f"{what} is not a number: {x!r}")
    if not 0.0 <= p <= 1.0:
        raise DecisionError(f"{what} = {p} is outside 0..1")
    return p


def _parse(name: str, question: dict, raw: dict) -> Answer:
    if not isinstance(raw, dict):
        raise DecisionError(f"answer '{name}' is missing")
    if question["type"] == "noul":
        p = _prob(raw.get("noul"), f"noul '{name}'")
        return Answer("noul", p, max(p, 1 - p), abs(p - 0.5) * 2, {"yes": p, "no": 1 - p})
    options = set(question["criteria"])
    picked = raw.get("choice")
    if picked not in options:
        raise DecisionError(f"choice '{name}' = {picked!r} is not one of {sorted(options)}")
    probs = {k: _prob(v, f"probability '{k}'") for k, v in (raw.get("probabilities") or {}).items()}
    if not set(probs) <= options:
        raise DecisionError(f"choice '{name}' has probabilities for options that were not offered")
    if probs and not 0.9 <= sum(probs.values()) <= 1.1:
        raise DecisionError(f"choice '{name}' probabilities sum to {sum(probs.values()):.2f}, not about 1")
    concentration = _prob(raw.get("confidence", 0.0), f"confidence '{name}'")
    if picked not in probs:
        raise DecisionError(f"choice '{name}' has no probability for the chosen option {picked!r}")
    return Answer("choice", picked, probs[picked], concentration, probs)


class DecisionClient:
    def __init__(self, base_url: str = OLLAMA_URL, model: str = DECISION_MODEL, timeout: float = HTTP_TIMEOUT):
        self.url = base_url.rstrip("/") + "/v1/systemone"
        self.model, self.timeout = model, timeout

    def ask(self, state, questions: dict) -> dict:
        """Send one request with all questions; return validated answers by question name."""
        body = {"model": self.model, "state": state, "questions": questions}
        try:
            resp = requests.post(self.url, json=body, timeout=self.timeout)
        except requests.RequestException as exc:
            raise DecisionError(f"decision model unreachable at {self.url}: {exc.__class__.__name__}") from exc
        if resp.status_code != 200:
            raise DecisionError(f"decision model returned HTTP {resp.status_code}: {resp.text[:200]}")
        try:
            answers = resp.json()["answers"]
        except (ValueError, KeyError) as exc:
            raise DecisionError("decision model reply has no 'answers'") from exc
        return {name: _parse(name, q, answers.get(name)) for name, q in questions.items()}
