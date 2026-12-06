"""Modeler agent: updates Remaining Useful Life (RUL) and thread-state estimates."""

from __future__ import annotations

from crewai import Agent, LLM, Task

from jev.jev_client import JevDecision


def estimate_rul_cycles(features: dict, jev_decision: JevDecision, nominal_life: float = 200.0) -> float:
    """Compute an interpretable RUL estimate (cycles) from cycle count and Jev state.

    - ``normal`` or ``condition_shift``: baseline remaining life minus observed cycles, floored at 10.
    - ``degraded``: penalizes remaining life proportionally to degradation probability and max |z|.
    """
    cycles = float(features.get("cycles", 0.0))
    base_remaining = max(10.0, nominal_life - cycles)

    if jev_decision.predicted_state == "degraded":
        p_deg = float(jev_decision.probabilities.get("degraded", jev_decision.confidence))
        z_penalty = min(0.75, float(features.get("max_abs_z", 0.0)) / 10.0)
        factor = max(0.15, 1.0 - 0.6 * p_deg - 0.3 * z_penalty)
        return round(max(1.0, base_remaining * factor), 1)

    return round(base_remaining, 1)


def build_modeler_agent(llm: LLM) -> Agent:
    """Create the CrewAI Modeler agent that updates RUL / health-state models."""
    return Agent(
        role="Prognostics RUL Modeler",
        goal="Update the Remaining Useful Life (RUL) estimate and state confidence based on Analyzer findings.",
        backstory="Reliability engineer translating telemetry diagnostics into quantitative RUL estimates.",
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )


def build_modeler_task(
    agent: Agent,
    thread_id: str,
    estimated_rul: float,
    analyzer_task: Task,
) -> Task:
    """Create the CrewAI Task for updating the RUL model using Analyzer context."""
    return Task(
        description=(
            f"Given the Analyzer's findings for `{thread_id}` and the baseline RUL heuristic "
            f"estimate of {estimated_rul} cycles, state the updated RUL assessment and key risk factors."
        ),
        expected_output="Updated RUL summary (2-4 sentences) with remaining cycles and uncertainty note.",
        agent=agent,
        context=[analyzer_task],
    )
