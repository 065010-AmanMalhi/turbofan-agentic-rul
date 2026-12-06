"""Analyzer agent: interprets Jev probabilities against raw z-score and FFT features."""

from __future__ import annotations

from crewai import Agent, LLM, Task

from jev.jev_client import JevDecision


def build_analyzer_agent(llm: LLM) -> Agent:
    """Create the CrewAI Analyzer agent responsible for signal-vs-Jev interpretation."""
    return Agent(
        role="Sensor Signal Analyzer",
        goal="Interpret Jev state probabilities against z-score and FFT evidence without confusing operating-condition shifts for faults.",
        backstory="Senior propulsion diagnostics engineer specializing in time-domain and spectral telemetry.",
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )


def build_analyzer_task(
    agent: Agent,
    thread_id: str,
    features: dict,
    jev_decision: JevDecision,
) -> Task:
    """Create the CrewAI Task that asks the Analyzer to interpret one sensor thread."""
    return Task(
        description=(
            f"Analyze engine thread `{thread_id}`.\n"
            f"Jev classification: state={jev_decision.predicted_state}, "
            f"confidence={jev_decision.confidence:.2f}, probabilities={jev_decision.probabilities}.\n"
            f"Extracted features: {features}.\n"
            "Explain whether the signal reflects normal operation, a non-anomalous operating-condition shift, "
            "or genuine degradation, citing the strongest supporting features."
        ),
        expected_output="Concise technical interpretation (3-5 sentences) citing z-score/FFT values and Jev probabilities.",
        agent=agent,
    )
