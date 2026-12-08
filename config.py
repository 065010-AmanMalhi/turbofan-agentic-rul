"""
config.py
---------
One place for every fixed value the project uses (paths, sensor lists, thresholds).

Why a single file: when the viva asks "why 125?" or "why 0.25?", the answer and the
value live in the same place, and changing a value here changes it everywhere.
Nothing in this file runs any computation.
"""

from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"                  # NASA C-MAPSS text files
BEARING_FILE = ROOT / "data" / "bearing" / "cwru_windows.npz"   # prepared CWRU windows
KNIME_OUT_DIR = ROOT / "knime_outputs"           # CSVs exported by the KNIME workflow
REFERENCE_OUT_DIR = ROOT / "reference_outputs"   # same CSVs made by reference_python/
RESULTS_DIR = ROOT / "results"                   # evaluation numbers quoted in the report
RUNS_DIR = ROOT / "runs"                         # one timestamped folder per pipeline run

# ---------------------------------------------------------------- NASA C-MAPSS turbofan data
# Column order of every C-MAPSS file: engine id, cycle, 3 operating settings, 21 sensors.
CMAPSS_COLUMNS = (
    ["unit_number", "time_in_cycles"]
    + [f"op_setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)
OP_COLUMNS = [f"op_setting_{i}" for i in range(1, 4)]

# The 14 sensors that change as an engine wears. The other 7 (1, 5, 6, 10, 16, 18, 19)
# are constant or almost constant within an operating state, so they carry no wear signal.
INFORMATIVE_SENSORS = [f"sensor_{i}" for i in (2, 3, 4, 7, 8, 9, 11, 12, 13, 14, 15, 17, 20, 21)]

# Number of operating states (flight conditions) per sub-dataset, as published by NASA.
# The Sensor Profiler re-discovers this from the data; this table is only used in tests.
KNOWN_STATES = {"FD001": 1, "FD002": 6, "FD003": 1, "FD004": 6}

HEALTHY_CYCLES = 30      # first 30 cycles of each training engine = "healthy" reference
RUL_CAP = 125            # standard practice: early in life RUL is not knowable, so cap labels at 125
HEALTH_FLAG_Z = 3.0      # health index (mean |z| over 14 sensors) above 3 = clearly abnormal
RANDOM_SEED = 42         # same seed in Python and KNIME so results are repeatable
RF_TREES = 200           # Random Forest size (same in KNIME)

# ---------------------------------------------------------------- CWRU bearing vibration data
BEARING_FS = 48_000      # samples per second (48 kHz drive-end accelerometer)
BEARING_WINDOW = 4096    # samples per analysis window (about 85 ms)
# Motor load (hp) -> shaft speed (rpm), from the CWRU Bearing Data Center tables.
BEARING_LOAD_RPM = {0: 1797, 1: 1772, 2: 1750, 3: 1730}
BEARING_HF_BAND = (2_000, 6_000)   # Hz band where bearing impacts ring the housing

# ---------------------------------------------------------------- method selection (z-score vs FFT)
PERIODICITY_FFT_MIN = 0.25   # stream medians: engines 0.10-0.15, bearings 0.70 (single engine
                             # sensor series reach 0.35, so the rule uses the stream median)
FFT_MIN_WINDOW = 256         # fewer samples than this give too few frequency bins to read

# ---------------------------------------------------------------- decisions and actions
CONFIDENCE_MIN = 0.70        # below this, a decision goes to a human
ACTIONS = ["log_only", "monitor", "schedule_maintenance", "ground_engine", "human_review"]
# Rule thresholds (used by the fallback scorer and as the code guard on model decisions)
RUL_GROUND = 15              # remaining cycles at or below which an engine must not fly
RUL_SCHEDULE = 40            # plan a shop visit
RUL_MONITOR = 80             # watch more closely

# ---------------------------------------------------------------- local services
# The college PC is shared with other groups, so this project uses its OWN containers on
# NON-default ports (docker-compose.yml): Ollama on 11435, n8n on 5680. That way it never
# talks to another group's Ollama or n8n by accident. Each value can be overridden with an
# environment variable of the same name (or a line in the .env file).
import os  # noqa: E402

def _setting(name: str, default: str) -> str:
    """Read a setting from the environment / .env file, falling back to the default."""
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return os.environ.get(name, value.strip())
    return os.environ.get(name, default)

OLLAMA_URL = _setting("OLLAMA_URL", "http://localhost:11435")
DECISION_MODEL = _setting("DECISION_MODEL", "tev1")   # Jev-style decision model (/v1/systemone)
CHAT_MODEL = _setting("CHAT_MODEL", "qwen2.5:3b")     # small chat model the crewAI agents reason with
N8N_ACTION_WEBHOOK = _setting("N8N_ACTION_WEBHOOK", "http://localhost:5680/webhook/turbofan-action")
HTTP_TIMEOUT = 300                 # seconds; generous because the first call loads the model on a CPU-only PC
# tev1 works with about 2,000 tokens of context (Ollama model notes), so the Planner sends
# a few units per request instead of all at once.
DECISION_BATCH = 4
