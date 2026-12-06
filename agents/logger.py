"""Timestamped Markdown logger for auditing every agent and pipeline stage."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path


class RunLogger:
    """Appends structured Markdown entries to ``logs/<run_timestamp>/<agent>.md``."""

    def __init__(self, base_dir: Path | str = "logs", run_timestamp: str | None = None) -> None:
        # Generate a filesystem-safe UTC timestamp once per pipeline run if not provided.
        timestamp = run_timestamp or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.run_dir: Path = Path(base_dir) / timestamp
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def log(self, agent_name: str, thread_id: str, section: str, content: str) -> Path:
        """Append a Markdown section for ``thread_id`` to ``<agent_name>.md`` and return its path."""
        log_path = self.run_dir / f"{agent_name}.md"
        # Write a top-level file header on first creation so each log is self-describing.
        if not log_path.exists():
            log_path.write_text(f"# {agent_name.capitalize()} Agent Log ({self.run_dir.name})\n\n", encoding="utf-8")

        entry_time = datetime.now(timezone.utc).isoformat(timespec="seconds")
        block = f"## {thread_id} — {section}\n*Logged at: {entry_time}*\n\n{content.strip()}\n\n---\n\n"
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(block)
        return log_path
