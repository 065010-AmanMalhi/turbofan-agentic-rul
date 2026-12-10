"""
agents/llm.py
-------------
The crewAI part of every agent: an LLM "reviewer" that reads the evidence and the
proposed decision, explains it in plain words, and may disagree.

- review(role, goal, backstory, evidence, ask_units) -> Review
    Builds one crewAI Agent + Task + Crew and runs it on the local chat model (Ollama,
    OpenAI-compatible endpoint <OLLAMA_URL>/v1). The task asks for a JSON object:
        {"agree": true/false, "flag_units": ["u17", ...], "explanation": "..."}
    - flag_units: units the reviewer thinks need a person (the Planner sends them to
      human_review). Only units that exist in `ask_units` are accepted.
    - If the LLM is not reachable or does not return valid JSON, the Review says so and
      changes nothing; the md file shows that the review was unavailable.
- offline_review(reason) -> Review used when the run is started with --offline.
"""

import json
import re
from dataclasses import dataclass, field

from config import CHAT_MODEL, OLLAMA_URL


@dataclass
class Review:
    agree: bool
    explanation: str
    flag_units: list = field(default_factory=list)
    source: str = "llm"            # "llm", "offline" or "unavailable"


def offline_review(reason: str = "run started with --offline") -> Review:
    return Review(True, f"LLM review not run ({reason}).", [], "offline")


def _extract_json(text: str) -> dict:
    """Small models sometimes wrap JSON in prose or code fences: take the first {...} block."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("no JSON object in reply")
    return json.loads(match.group(0))


def review(role: str, goal: str, backstory: str, evidence: str, ask_units=(),
           model: str = CHAT_MODEL, base_url: str = OLLAMA_URL, timeout: int = 300) -> Review:
    try:
        from crewai import LLM, Agent, Crew, Process, Task   # imported here: heavy library

        llm = LLM(model=f"openai/{model}", base_url=base_url.rstrip("/") + "/v1",
                  api_key="ollama", temperature=0.1, timeout=timeout)
        agent = Agent(role=role, goal=goal, backstory=backstory, llm=llm,
                      allow_delegation=False, verbose=False, max_iter=2)
        task = Task(
            description=(
                f"{evidence}\n\n"
                "Review the evidence and the proposed decision above. Reply with ONLY a JSON object:\n"
                '{"agree": true or false, "flag_units": [ids of units that need a human, may be empty], '
                '"explanation": "3 to 5 sentences, citing the numbers"}'
            ),
            expected_output="A JSON object with keys agree, flag_units, explanation.",
            agent=agent,
        )
        raw = str(Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False).kickoff())
        data = _extract_json(raw)
        allowed = {str(u) for u in ask_units}
        flags = [str(u) for u in data.get("flag_units", []) if str(u) in allowed]
        return Review(bool(data.get("agree", True)), str(data.get("explanation", "")).strip(), flags, "llm")
    except Exception as exc:       # the pipeline must finish even if the LLM is down
        return Review(True, f"LLM review unavailable ({exc.__class__.__name__}: {str(exc)[:160]}). "
                            "Decision stands on the decision model and the code guard.", [], "unavailable")
