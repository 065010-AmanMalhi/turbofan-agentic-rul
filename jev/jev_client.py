"""Jev-style typed-probability decision client backed by local Ollama."""

from __future__ import annotations

import json
from typing import Literal

import requests
from pydantic import BaseModel, Field, ValidationError, model_validator

JevState = Literal["normal", "degraded", "condition_shift"]
EXPECTED_STATES: tuple[JevState, ...] = ("normal", "degraded", "condition_shift")

# Strict JSON Schema passed to Ollama's structured-output `format` parameter.
JEV_JSON_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "predicted_state": {
            "type": "string",
            "enum": list(EXPECTED_STATES),
        },
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "probabilities": {
            "type": "object",
            "properties": {
                "normal": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "degraded": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "condition_shift": {"type": "number", "minimum": 0.0, "maximum": 1.0},
            },
            "required": list(EXPECTED_STATES),
            "additionalProperties": False,
        },
    },
    "required": ["predicted_state", "confidence", "probabilities"],
    "additionalProperties": False,
}


class JevClientError(Exception):
    """Raised when Ollama is unreachable or violates the Jev probability contract."""


class JevDecision(BaseModel):
    """Calibrated state classification returned by the Jev decision layer."""

    predicted_state: JevState
    confidence: float = Field(ge=0.0, le=1.0)
    probabilities: dict[JevState, float]
    model: str

    @model_validator(mode="after")
    def _validate_probability_contract(self) -> JevDecision:
        """Enforce all 3 state keys, [0, 1] bounds, and argmax consistency."""
        if set(self.probabilities.keys()) != set(EXPECTED_STATES):
            raise ValueError(f"probabilities must contain exactly {EXPECTED_STATES}")
        for state, prob in self.probabilities.items():
            if not (0.0 <= prob <= 1.0):
                raise ValueError(f"probability for {state} out of [0, 1]: {prob}")
        top_state = max(self.probabilities, key=lambda k: self.probabilities[k])
        if self.predicted_state != top_state:
            raise ValueError(
                f"predicted_state '{self.predicted_state}' does not match argmax '{top_state}'"
            )
        return self


def classify_thread_state(
    state_payload: dict,
    model: str = "qwen2.5:3b",
    base_url: str = "http://localhost:11434",
    timeout: float = 120.0,
) -> JevDecision:
    """Send a sensor-thread feature state to Ollama and return a validated ``JevDecision``."""
    system_prompt = (
        "You are a Jev-style probabilistic decision classifier for NASA CMAPSS turbofan sensor threads. "
        "Output ONLY JSON matching the schema. Do NOT generate prose.\n"
        "Decision rules:\n"
        "- 'condition_shift': op_setting_std >= 0.5 (multi-regime operating condition shift, e.g. FD002).\n"
        "- 'degraded': op_setting_std < 0.5 AND (max_abs_z >= 3.0 OR len(flagged_sensors) >= 2).\n"
        "- 'normal': op_setting_std < 0.5 AND max_abs_z < 3.0 AND len(flagged_sensors) < 2.\n"
        "Examples:\n"
        'Input: {"op_setting_std": 0.002, "max_abs_z": 12.0, "flagged_sensors": ["sensor_2","sensor_3","sensor_4"]} -> '
        '{"predicted_state":"degraded","confidence":0.88,"probabilities":{"normal":0.07,"degraded":0.88,"condition_shift":0.05}}\n'
        'Input: {"op_setting_std": 15.2, "max_abs_z": 2.7, "flagged_sensors": ["sensor_4"]} -> '
        '{"predicted_state":"condition_shift","confidence":0.82,"probabilities":{"normal":0.10,"degraded":0.08,"condition_shift":0.82}}\n'
        'Input: {"op_setting_std": 0.001, "max_abs_z": 1.4, "flagged_sensors": []} -> '
        '{"predicted_state":"normal","confidence":0.90,"probabilities":{"normal":0.90,"degraded":0.06,"condition_shift":0.04}}'
    )
    body = {
        "model": model,
        "stream": False,
        "format": JEV_JSON_SCHEMA,
        "options": {"temperature": 0.0},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(state_payload)},
        ],
    }

    try:
        resp = requests.post(f"{base_url.rstrip('/')}/api/chat", json=body, timeout=timeout)
        resp.raise_for_status()
        raw_content = resp.json()["message"]["content"]
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        raise JevClientError(f"Jev/Ollama contract failure: {exc}") from exc

    try:
        parsed = json.loads(raw_content)
        decision = JevDecision(**parsed, model=model)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise JevClientError(f"Jev returned invalid JSON/schema (no prose allowed): {exc}") from exc

    prob_sum = sum(decision.probabilities.values())
    if not (0.95 <= prob_sum <= 1.05):
        raise JevClientError(f"Jev probabilities must sum to ~1.0, got {prob_sum:.4f}")

    return decision
