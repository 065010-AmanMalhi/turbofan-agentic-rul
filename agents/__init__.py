"""
The four agents of the pipeline, in the order they run:

1. profiler.py  Sensor Profiler      - measures each data stream (states, periodicity, size)
2. selector.py  Method Selector      - decides z-score or FFT per stream
3. analyst.py   Prognostics Analyst  - runs the chosen analysis (KNIME results / FFT branch)
4. planner.py   Maintenance Planner  - decides an action per unit and sends work orders to n8n

How every agent works (the same pattern in each file):
  tools (plain Python, tested)  ->  numbers
  decision model (Jev-style)    ->  proposed decision with probabilities
  code guard (decision/rules)   ->  accept / override / send to a human
  crewAI agent (LLM)            ->  reviews the evidence, can flag what it disagrees with
  run_folder                    ->  writes NN_<agent>.md with all of the above
"""

import os
from pathlib import Path

# crewAI writes a small local store; keep it inside the project so it works on locked-down PCs
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
_store = Path(__file__).resolve().parent.parent / ".crewai_local"
_store.mkdir(exist_ok=True)
os.environ.setdefault("CREWAI_STORAGE_DIR", str(_store))
