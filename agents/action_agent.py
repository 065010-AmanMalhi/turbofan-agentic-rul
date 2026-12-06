"""Action agent: selects response tier and triggers the n8n automation webhook."""

from __future__ import annotations

from typing import Literal

import requests
from crewai import Agent, LLM, Task

from jev.jev_client import JevDecision

ActionType = Literal["log_only", "flag_review", "trigger_alert"]


def decide_action(jev_decision: JevDecision, estimated_rul: float) -> ActionType:
    """Map Jev state and RUL estimate to a deterministic operational action."""
    if jev_decision.predicted_state == "degraded" and (
        estimated_rul <= 60.0 or jev_decision.confidence >= 0.75
    ):
        return "trigger_alert"
    if jev_decision.predicted_state in ("degraded", "condition_shift"):
        return "flag_review"
    return "log_only"


def dispatch_n8n_webhook(
    webhook_url: str,
    payload: dict,
    timeout: float = 5.0,
) -> tuple[int | None, str]:
    """POST the action payload to n8n and return ``(http_status_or_None, detail_message)``."""
    try:
        resp = requests.post(webhook_url, json=payload, timeout=timeout)
        return resp.status_code, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except (requests.RequestException, ConnectionError, OSError) as exc:
        return None, f"Webhook unreachable: {exc}"


def build_action_agent(llm: LLM) -> Agent:
    """Create the CrewAI Action agent that recommends and dispatches automated responses."""
    return Agent(
        role="Automation Action Coordinator",
        goal="Select the right operational response (log_only, flag_review, trigger_alert) and explain the n8n trigger.",
        backstory="Operations automation lead connecting predictive maintenance signals to n8n workflows.",
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )


def build_action_task(
    agent: Agent,
    thread_id: str,
    action: ActionType,
    estimated_rul: float,
    modeler_task: Task,
) -> Task:
    """Create the CrewAI Task that documents the final action decision."""
    return Task(
        description=(
            f"For `{thread_id}` (RUL={estimated_rul} cycles, selected action=`{action}`), "
            "write the operational action rationale to be dispatched to the n8n automation webhook."
        ),
        expected_output="Action rationale (2-3 sentences) confirming the selected response tier and next steps.",
        agent=agent,
        context=[modeler_task],
    )
