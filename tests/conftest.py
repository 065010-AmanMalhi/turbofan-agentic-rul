import os
from pathlib import Path

# Keep CrewAI's local credential/storage files inside the project tree during tests
# so sandboxed or CI environments without AppData write access do not fail on import.
_local_crewai = Path(__file__).resolve().parent.parent / ".pytest_cache" / "crewai_appdata"
_local_crewai.mkdir(parents=True, exist_ok=True)
os.environ["LOCALAPPDATA"] = str(_local_crewai)
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
