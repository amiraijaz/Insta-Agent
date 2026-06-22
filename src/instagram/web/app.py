"""FastAPI web interface for the Instagram content-strategy crew.

Serves a single-page UI and exposes a small job API. A crew run takes a few
minutes and costs money/API quota, so runs happen in a background thread and the
frontend polls for status. Results are kept in an in-memory store (process-local;
they disappear on restart, which is fine for a single-user local tool).
"""

from __future__ import annotations

import datetime
import os
import sys
import threading
import uuid
from pathlib import Path

# crewai's verbose output prints emojis and box-drawing characters. On Windows
# the default console codec (cp1252) can't encode these and the run dies with a
# UnicodeEncodeError, so force UTF-8 (replacing anything unmappable) up front.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Load .env before importing the crew so API keys are available.
load_dotenv()

STATIC_DIR = Path(__file__).parent / "static"

# Friendly, ordered metadata for each task the crew runs. The crew exposes its
# tasks in definition order, so we zip this list against crew.tasks by index.
STAGES = [
    {"key": "market_research", "title": "Market Research", "icon": "🔍",
     "agent": "Instagram Market Researcher"},
    {"key": "content_strategy", "title": "Content Strategy", "icon": "🗓️",
     "agent": "Instagram Content Strategist"},
    {"key": "visual_content_creation", "title": "Visual Direction", "icon": "🎨",
     "agent": "Instagram Visual Creator"},
    {"key": "copywriting", "title": "Copywriting", "icon": "✍️",
     "agent": "Instagram Copywriter"},
    {"key": "report_final_content_strategy", "title": "Final Strategy Report",
     "icon": "📋", "agent": "Instagram Content Strategist"},
]

app = FastAPI(title="Instagram Crew", docs_url="/api/docs")

# Allow a separately hosted frontend (e.g. on Vercel) to call this API directly.
# Set ALLOWED_ORIGINS to a comma-separated list in production; defaults to "*".
_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins or ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# job_id -> dict(status, stages, error, started_at, finished_at)
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


class GenerateRequest(BaseModel):
    instagram_description: str = Field(..., min_length=1, max_length=2000)
    topic_of_the_week: str = Field(..., min_length=1, max_length=500)


def _output_text(output) -> str | None:
    """Best-effort extraction of output text from a TaskOutput across crewai versions."""
    if output is None:
        return None
    if isinstance(output, str):
        return output.strip() or None
    for attr in ("raw", "raw_output", "exported_output", "result", "summary"):
        value = getattr(output, attr, None)
        if value:
            return str(value)
    text = str(output).strip()
    return text or None


def _make_task_callback(job_id: str):
    """Return a per-task callback that records each stage's output as it completes.

    crewai invokes this after every task finishes, in task order, so a simple
    counter maps each callback to the corresponding stage.
    """
    def callback(task_output) -> None:
        with _jobs_lock:
            job = _jobs.get(job_id)
            if job is None:
                return
            index = job["completed"]
            if index < len(job["stages"]):
                job["stages"][index]["output"] = (
                    _output_text(task_output) or "_No output produced for this stage._"
                )
                job["stages"][index]["state"] = "done"
            job["completed"] = index + 1

    return callback


def _run_crew(job_id: str, inputs: dict) -> None:
    """Run the crew in a background thread and record per-stage output."""
    # Imported lazily so the server can boot even if crew deps are misconfigured.
    from instagram.crew import Instagram

    try:
        crew = Instagram().crew()

        # Attach a live per-task callback for real-time progress. If the installed
        # crewai version doesn't support assigning it, we fall back to post-hoc
        # extraction from crew.tasks after kickoff.
        try:
            crew.task_callback = _make_task_callback(job_id)
        except Exception:
            pass

        crew.kickoff(inputs=inputs)

        # Fallback / completeness pass: fill any stage the callback didn't capture.
        tasks = list(getattr(crew, "tasks", []) or [])
        with _jobs_lock:
            job = _jobs[job_id]
            for index, stage in enumerate(job["stages"]):
                if not stage.get("output") and index < len(tasks):
                    text = _output_text(getattr(tasks[index], "output", None))
                    if text:
                        stage["output"] = text
                        stage["state"] = "done"
            job["completed"] = len(job["stages"])
            job.update(
                status="done",
                finished_at=datetime.datetime.now().isoformat(timespec="seconds"),
            )
    except Exception as exc:  # surface the failure to the UI instead of dying silently
        with _jobs_lock:
            _jobs[job_id].update(
                status="error",
                error=f"{type(exc).__name__}: {exc}",
                finished_at=datetime.datetime.now().isoformat(timespec="seconds"),
            )


@app.post("/api/generate")
def generate(req: GenerateRequest) -> dict:
    job_id = uuid.uuid4().hex
    inputs = {
        "current_date": datetime.datetime.now().strftime("%Y-%m-%d"),
        "instagram_description": req.instagram_description.strip(),
        "topic_of_the_week": req.topic_of_the_week.strip(),
    }
    with _jobs_lock:
        _jobs[job_id] = {
            "status": "running",
            "completed": 0,
            "stages": [{**meta, "output": None, "state": "pending"} for meta in STAGES],
            "error": None,
            "started_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "finished_at": None,
            "plan": STAGES,
        }
    threading.Thread(target=_run_crew, args=(job_id, inputs), daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Unknown job id")
        return {"job_id": job_id, **job}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main() -> None:
    """Entry point for `poetry run instagram-web`.

    Binds 0.0.0.0 and honors $PORT so the same command works locally and on
    hosts like Render/Railway/Fly that inject a port.
    """
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("instagram.web.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
