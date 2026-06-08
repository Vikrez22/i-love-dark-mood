import json
import os
import time
import asyncio
import tempfile
import threading
from pathlib import Path

import fitz
from fastapi import FastAPI, BackgroundTasks, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sse_starlette.sse import EventSourceResponse

from .jobs import JOBS, create_job, update_job, get_job, delete_job
from .processor import convert_pdf
from .themes import THEMES, DEFAULT_THEME

# ── App setup ────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="i ❤️ dark mood")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

TEMP_DIR: str = ""


@app.on_event("startup")
async def startup():
    global TEMP_DIR
    TEMP_DIR = tempfile.mkdtemp(prefix="darkread_")
    # Start cleanup background thread
    t = threading.Thread(target=_cleanup_loop, daemon=True)
    t.start()


# ── Cleanup ───────────────────────────────────────────────────────────────────

def _cleanup_loop():
    """Every 15 minutes, delete temp files older than 1 hour."""
    while True:
        time.sleep(900)
        cutoff = time.time() - 3600
        for fname in os.listdir(TEMP_DIR):
            fpath = os.path.join(TEMP_DIR, fname)
            try:
                if os.path.getmtime(fpath) < cutoff:
                    os.remove(fpath)
            except Exception:
                pass


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.post("/api/convert")
async def api_convert(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    theme: str = Form(DEFAULT_THEME),
):
    # Validate theme
    if theme not in THEMES:
        raise HTTPException(400, f"Unknown theme '{theme}'")

    # Read uploaded bytes
    data = await file.read()

    # Validate PDF magic bytes
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "Uploaded file is not a valid PDF")

    # Derive clean original name
    original_name = Path(file.filename or "document").stem

    # Create job
    job_id = create_job(theme, original_name)

    # Save input file
    input_path = os.path.join(TEMP_DIR, f"{job_id}_input.pdf")
    output_path = os.path.join(TEMP_DIR, f"{job_id}_output.pdf")

    with open(input_path, "wb") as f:
        f.write(data)

    update_job(job_id, input_path=input_path, output_path=output_path)

    # Launch conversion in background
    background_tasks.add_task(_run_conversion, job_id, input_path, output_path, theme)

    return {"job_id": job_id}


def _run_conversion(job_id: str, input_path: str, output_path: str, theme: str):
    """Runs in FastAPI's background task thread pool."""
    update_job(job_id, status="processing")

    def on_progress(current: int, total: int):
        percent = round((current / total) * 100, 1)
        update_job(job_id, page=current, total=total, percent=percent)

    try:
        convert_pdf(input_path, output_path, theme, on_progress)
        update_job(job_id, status="done", percent=100.0)
    except fitz.PasswordError:
        update_job(job_id, status="error", error="This PDF is password-protected. Remove the password and try again.")
    except fitz.FileDataError:
        update_job(job_id, status="error", error="Could not read the PDF. The file may be corrupted.")
    except Exception as e:
        update_job(job_id, status="error", error=f"Conversion failed: {str(e)}")


@app.get("/api/progress/{job_id}")
async def api_progress(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    async def event_generator():
        while True:
            j = get_job(job_id)
            if not j:
                yield {"data": json.dumps({"status": "error", "message": "Job not found"})}
                return

            if j["status"] == "processing" or j["status"] == "queued":
                yield {
                    "data": json.dumps({
                        "status": "processing",
                        "page": j["page"],
                        "total": j["total"],
                        "percent": j["percent"],
                    })
                }
            elif j["status"] == "done":
                yield {
                    "data": json.dumps({
                        "status": "done",
                        "download_url": f"/api/download/{job_id}",
                    })
                }
                return
            elif j["status"] == "error":
                yield {
                    "data": json.dumps({"status": "error", "message": j["error"]})
                }
                return

            await asyncio.sleep(0.3)

    return EventSourceResponse(event_generator())


@app.get("/api/download/{job_id}")
async def api_download(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] != "done":
        raise HTTPException(400, "Conversion not complete")
    if not os.path.exists(job["output_path"]):
        raise HTTPException(404, "Output file not found")

    filename = f"{job['original_name']}_dark.pdf"
    return FileResponse(
        path=job["output_path"],
        media_type="application/pdf",
        filename=filename,
    )


@app.delete("/api/job/{job_id}")
async def api_delete_job(job_id: str):
    job = get_job(job_id)
    if job:
        for key in ("input_path", "output_path"):
            path = job.get(key)
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass
        delete_job(job_id)
    return {"ok": True}
