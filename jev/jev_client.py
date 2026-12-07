"""Jev behavioral-contract client using local Ollama structured JSON output.

TypeSafe AI's Jev models accept a structured state and return calibrated
class probabilities without generating free-form prose. Because TypeSafe AI's
proprietary weights are not open-sourced, this module enforces the exact same
typed-probability contract locally against Ollama's ``/api/chat`` JSON-schema
mode, keeping the pipeline 100% offline, zero-cost, and reproducible.
"""

from __future__ import annotations

import json
from typing import Literal

import requests
from pydantic import BaseModel, Field, ValidationError

JevState = Literal["normal", "degraded", "condition_shift"]

_JEV_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "predicted_state": {
            "type": "string",
            "enum": ["normal", "degraded", "condition_shift"],
        },
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "probabilities": {
            "type": "object",
            "properties": {
                "normal": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "degraded": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "condition_shift": {"type": "number", "minimum": 0.0, "maximum": 1.0},
            },
            "required": ["normal", "degraded", "condition_shift"],
        },
    },
    "required": ["predicted_state", "confidence", "probabilities"],
}


class JevClientError(Exception):
    """Raised when Ollama is unreachable or violates the Jev JSON contract."""


class JevDecision(BaseModel):
    """Calibrated state classification returned by the Jev decision layer."""

    predicted_state: JevState
    confidence: float = Field(ge=0.0, le=1.0)
    probabilities: dict[JevState, float]
    model: str


def classify_thread_state(
    state_payload: dict,
    model: str = "qwen2.5:3b",
    base_url: str = "http://localhost:11434",
    timeout: float = 120.0,
) -> JevDecision:
    """Send a sensor-thread feature state to Ollama and return a validated ``JevDecision``."""
    system_prompt = (
        "You are a Jev-style probabilistic decision classifier for turbofan sensor threads. "
        "Given the JSON state metrics (z-score drift, FFT spectral features, and operating-condition "
        "shifts), output ONLY calibrated probabilities for 'normal', 'degraded', and 'condition_shift' "
        "that sum to 1.0, plus 'predicted_state' and 'confidence'. Do not output prose."
    )
    body = {
        "model": model,
        "stream": False,
        "format": _JEV_JSON_SCHEMA,
        "options": {"temperature": 0.0},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(state_payload, default=str)},
        ],
    }

    try:
        resp = requests.post(f"{base_url.rstrip('/')}/api/chat", json=body, timeout=timeout)
        resp.raise_for_status()
        raw_content = resp.json()["message"]["content"]
        parsed = json.loads(raw_content)
    except (requests.RequestException, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise JevClientError(f"Jev/Ollama contract failure: {exc}") from exc

    try:
        decision = JevDecision(**parsed, model=model)
    except (ValidationError, TypeError) as exc:
        raise JevClientError(f"Invalid Jev schema output: {exc}") from exc

    # Ensure every probability is bounded and the distribution sums cleanly to ~1.0.
    probs = decision.probabilities
    if any(p < 0.0 or p > 1.0 for p in probs.values()):
        raise JevClientError(f"Probabilities out of [0, 1] bounds: {probs}")
    total = sum(probs.values())
    if abs(total - 1.0) > 0.05 or total <= 0.0:
        raise JevClientError(f"Probabilities must sum to ~1.0, got {total:.4f}")

    # Normalize tiny floating-point rounding drift.
    decision.probabilities = {k: round(v / total, 4) for k, v in probs.items()}
    return decision
