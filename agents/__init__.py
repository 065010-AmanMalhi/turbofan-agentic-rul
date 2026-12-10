"""
The four agents of the pipeline, in the order they run:

1. profiler.py  Sensor Profiler      - measures each data stream (states, periodicity, size)
2. selector.py  Method Selector      - decides z-score or FFT per stream
3. analyst.py   Prognostics Analyst  - runs the chosen analysis (KNIME results / FFT branch)
4. planner.py   Maintenance Planner  - decides an action per unit and sends work orders to n8n

What drives each agent's decision:
  Profiler  tools (k-Means + silhouette, periodicity)                       + LLM reviewer comments
  Selector  decision model "is it periodic?" (advisory, recorded) + binding code rule + LLM reviewer
  Analyst   KNIME / FFT results + fixed health-state thresholds             + LLM reviewer comments
  Planner   decision model per unit (binding) -> code guard (override / escalate)
            -> LLM reviewer may send units to a person -> n8n carries out the actions
Every agent writes NN_<agent>.md through run_folder; reviewer disagreements are listed in
00_run_summary.md.
"""

import os
from pathlib import Path

# crewAI writes a small local store; keep it inside the project so it works on locked-down PCs
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
_store = Path(__file__).resolve().parent.parent / ".crewai_local"
_store.mkdir(exist_ok=True)
os.environ.setdefault("CREWAI_STORAGE_DIR", str(_store))
