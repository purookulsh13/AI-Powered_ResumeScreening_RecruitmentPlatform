import sqlite3
import uuid

from fastapi import APIRouter, Depends, Response

from ..schemas import JobInput, JobUpdate, VersionInput
from .dependencies import get_db, require_hr
from .errors import api_error

router = APIRouter(prefix="/api/jobs")


def get_job(db: sqlite3.Connection, job_id: str):
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise api_error(404, "NOT_FOUND", "Job not found.")
    job = dict(row)
    job["skills"] = [dict(skill) for skill in db.execute(
        "SELECT id, display_name, weight, version FROM job_skills WHERE job_id = ? ORDER BY rowid", (job_id,)
    )]
    return job


@router.get("")
def list_jobs(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    ids = db.execute("SELECT id FROM jobs ORDER BY created_at DESC, rowid DESC").fetchall()
    return [get_job(db, row["id"]) for row in ids]


@router.post("", status_code=201)
def create_job(payload: JobInput, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    job_id = str(uuid.uuid4())
    with db:
        db.execute(
            "INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES (?, ?, ?, ?)",
            (job_id, payload.title, payload.min_experience_years, payload.max_experience_years),
        )
        db.executemany(
            "INSERT INTO job_skills (id, job_id, display_name, normalized_name) VALUES (?, ?, ?, ?)",
            [(str(uuid.uuid4()), job_id, skill, skill.casefold()) for skill in payload.skills],
        )
    return get_job(db, job_id)


@router.patch("/{job_id}")
def edit_job(job_id: str, payload: JobUpdate, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = get_job(db, job_id)
        if job["version"] != payload.expected_version:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        old_skills = {s["display_name"].casefold(): s for s in job["skills"]}
        new_skills = {s.casefold(): s for s in payload.skills}
        changed = (
            [s["display_name"] for s in job["skills"]] != payload.skills
            or job["min_experience_years"] != payload.min_experience_years
            or job["max_experience_years"] != payload.max_experience_years
        )
        db.execute(
            """UPDATE jobs SET title = ?, min_experience_years = ?, max_experience_years = ?,
               requirements_revision = requirements_revision + ?, version = version + 1,
               updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (payload.title, payload.min_experience_years, payload.max_experience_years, int(changed), job_id),
        )
        for key, old in old_skills.items():
            if key not in new_skills:
                db.execute("DELETE FROM job_skills WHERE id = ?", (old["id"],))
            elif old["display_name"] != new_skills[key]:
                db.execute("UPDATE job_skills SET display_name = ?, version = version + 1 WHERE id = ?", (new_skills[key], old["id"]))
        for key, name in new_skills.items():
            if key not in old_skills:
                db.execute("INSERT INTO job_skills (id, job_id, display_name, normalized_name) VALUES (?, ?, ?, ?)",
                           (str(uuid.uuid4()), job_id, name, key))
    return get_job(db, job_id)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: str, payload: VersionInput, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = get_job(db, job_id)
        if job["version"] != payload.expected_version:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        if db.execute("SELECT 1 FROM applications WHERE job_id = ?", (job_id,)).fetchone():
            raise api_error(409, "JOB_HAS_APPLICATIONS", "This job has applications and cannot be deleted.")
        db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    return Response(status_code=204)
