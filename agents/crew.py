"""Sequential CrewAI orchestration: Analyzer -> Modeler -> Action with Markdown logging."""

from __future__ import annotations

from typing import Literal

from crewai import Crew, LLM, Process
from pydantic import BaseModel

from agents.action_agent import (
    ActionType,
    build_action_agent,
    build_action_task,
    decide_action,
    dispatch_n8n_webhook,
)
from agents.analyzer_agent import build_analyzer_agent, build_analyzer_task
from agents.logger import RunLogger
from agents.modeler_agent import (
    build_modeler_agent,
    build_modeler_task,
    estimate_rul_cycles,
)
from jev.jev_client import JevDecision


class CrewRunResult(BaseModel):
    """Structured outcome of running the 3-agent CrewAI pipeline on one thread."""

    thread_id: str
    analyzer_summary: str
    estimated_rul: float
    action: ActionType
    webhook_status: int | None
    log_files: list[str]


def _task_text(task, fallback: str) -> str:
    """Extract text from a completed CrewAI Task output, falling back cleanly."""
    output = getattr(task, "output", None)
    raw = getattr(output, "raw", None) if output is not None else None
    return str(raw).strip() if raw else fallback


def run_thread_crew(
    thread_id: str,
    features: dict,
    jev_decision: JevDecision,
    logger: RunLogger,
    n8n_webhook_url: str = "http://localhost:5678/webhook/sensor-action",
    llm_model: str = "ollama/qwen2.5:3b",
    ollama_base_url: str = "http://localhost:11434",
) -> CrewRunResult:
    """Run Analyzer -> Modeler -> Action sequentially for ``thread_id`` and log every stage."""
    estimated_rul = estimate_rul_cycles(features, jev_decision)
    action: ActionType = decide_action(jev_decision, estimated_rul)

    llm = LLM(model=llm_model, base_url=ollama_base_url, temperature=0.1)
    analyzer = build_analyzer_agent(llm)
    modeler = build_modeler_agent(llm)
    actor = build_action_agent(llm)

    t_analyze = build_analyzer_task(analyzer, thread_id, features, jev_decision)
    t_model = build_modeler_task(modeler, thread_id, estimated_rul, t_analyze)
    t_action = build_action_task(actor, thread_id, action, estimated_rul, t_model)

    crew = Crew(
        agents=[analyzer, modeler, actor],
        tasks=[t_analyze, t_model, t_action],
        process=Process.sequential,
        verbose=False,
    )
    crew_result = str(crew.kickoff())

    analyzer_text = _task_text(
        t_analyze,
        f"Jev state `{jev_decision.predicted_state}` (conf={jev_decision.confidence:.2f}); "
        f"features={features}. Crew output: {crew_result}",
    )
    modeler_text = _task_text(
        t_model,
        f"Updated RUL estimate: {estimated_rul} cycles based on state `{jev_decision.predicted_state}`.",
    )
    action_rationale = _task_text(
        t_action,
        f"Selected action `{action}` for `{thread_id}` (RUL={estimated_rul} cycles).",
    )

    payload = {
        "thread_id": thread_id,
        "predicted_state": jev_decision.predicted_state,
        "confidence": jev_decision.confidence,
        "estimated_rul": estimated_rul,
        "action": action,
        "summary": action_rationale,
    }
    webhook_status, webhook_detail = dispatch_n8n_webhook(n8n_webhook_url, payload)

    p1 = logger.log(
        "analyzer",
        thread_id,
        "Signal & Jev Interpretation",
        f"**Jev Decision:** `{jev_decision.predicted_state}` ({jev_decision.probabilities})\n\n{analyzer_text}",
    )
    p2 = logger.log(
        "modeler",
        thread_id,
        "RUL & State Update",
        f"**Estimated RUL:** {estimated_rul} cycles\n\n{modeler_text}",
    )
    p3 = logger.log(
        "action",
        thread_id,
        "Action & n8n Dispatch",
        f"**Action:** `{action}`\n**n8n Status:** {webhook_detail}\n\n{action_rationale}",
    )

    return CrewRunResult(
        thread_id=thread_id,
        analyzer_summary=analyzer_text,
        estimated_rul=estimated_rul,
        action=action,
        webhook_status=webhook_status,
        log_files=[str(p1), str(p2), str(p3)],
    )
