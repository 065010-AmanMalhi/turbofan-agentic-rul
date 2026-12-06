"""CrewAI agents and shared Markdown run logger package."""

import os
from pathlib import Path

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

# Ensure CrewAI's local credential/storage directory is writable in restricted environments.
_local_app_data = os.environ.get("LOCALAPPDATA", "")
_crewai_dir = Path(_local_app_data) / "crewai" if _local_app_data else None
try:
    if _crewai_dir is None:
        raise PermissionError("LOCALAPPDATA unset")
    _crewai_dir.mkdir(parents=True, exist_ok=True)
    _probe = _crewai_dir / ".write_probe"
    _probe.write_text("ok", encoding="utf-8")
    _probe.unlink(missing_ok=True)
except OSError:
    _fallback = Path(__file__).resolve().parent.parent / ".crewai_local"
    _fallback.mkdir(parents=True, exist_ok=True)
    os.environ["LOCALAPPDATA"] = str(_fallback)
