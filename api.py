"""
api.py
------
A tiny web service so n8n can start a pipeline run (n8n -> HTTP Request -> POST /run).

Endpoints
- GET  /health            -> {"status": "ok"}
- POST /run               body (all optional): {"offline": false, "no_llm": false}
                          runs run_pipeline.run() and returns the run folder and its summary

Start (inside Docker this happens automatically, see docker-compose.yml):
    uvicorn api:app --host 0.0.0.0 --port 8765
Only one run at a time: a second request while a run is going gets HTTP 409.
"""

import threading

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import run_pipeline

app = FastAPI(title="Turbofan agentic pipeline")
_lock = threading.Lock()


class RunRequest(BaseModel):
    offline: bool = False
    no_llm: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/run")
def run(req: RunRequest = RunRequest()) -> dict:
    if not _lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="a run is already in progress")
    try:
        folder = run_pipeline.run(offline=req.offline, use_llm=not req.no_llm, log=lambda *a: None)
        return {"status": "done", "run_folder": f"runs/{folder.name}",
                "summary": (folder / "00_run_summary.md").read_text(encoding="utf-8")}
    finally:
        _lock.release()
