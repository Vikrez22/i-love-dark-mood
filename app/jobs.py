import uuid
from typing import Optional

JOBS: dict[str, dict] = {}


def create_job(theme: str, original_name: str) -> str:
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "job_id": job_id,
        "status": "queued",
        "page": 0,
        "total": 0,
        "percent": 0.0,
        "input_path": None,
        "output_path": None,
        "original_name": original_name,
        "theme": theme,
        "error": None,
    }
    return job_id


def update_job(job_id: str, **kwargs) -> None:
    if job_id in JOBS:
        JOBS[job_id].update(kwargs)


def get_job(job_id: str) -> Optional[dict]:
    return JOBS.get(job_id)


def delete_job(job_id: str) -> None:
    JOBS.pop(job_id, None)
