"""
agents/run_folder.py
--------------------
Creates runs/YYYY-MM-DD_HH-MM-SS/ (local time) for one pipeline run and writes every
agent's Markdown report and the machine-readable decisions into it.

Class
- RunFolder(base_dir) .path, .write_md(filename, title, body), .write_json(filename, data)
"""

import json
from datetime import datetime
from pathlib import Path

from config import RUNS_DIR


class RunFolder:
    def __init__(self, base_dir: Path = RUNS_DIR, now: datetime | None = None):
        stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
        self.path = Path(base_dir) / stamp
        suffix = 1
        while self.path.exists():                     # two runs in the same second
            self.path = Path(base_dir) / f"{stamp}_{suffix}"
            suffix += 1
        self.path.mkdir(parents=True)
        self.id = self.path.name

    def write_md(self, filename: str, title: str, body: str) -> Path:
        header = f"# {title}\n\n*Run `{self.id}` · written {datetime.now():%Y-%m-%d %H:%M:%S}*\n\n"
        out = self.path / filename
        out.write_text(header + body.strip() + "\n", encoding="utf-8")
        return out

    def write_json(self, filename: str, data) -> Path:
        out = self.path / filename
        out.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return out
