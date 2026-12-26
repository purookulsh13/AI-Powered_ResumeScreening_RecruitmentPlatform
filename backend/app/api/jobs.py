import sqlite3
import uuid

from fastapi import APIRouter, Depends, Response

from ..db import record_audit, saved_job_ids, set_saved_job
from ..schemas import JobInput, JobUpdate, VersionInput
from .dependencies import get_db, require_hr
from .errors import api_error

router = APIRouter(prefix="/api/jobs")


def get_job(db: sqlite3.Connection, job_id: str):
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise api_error(404, "NOT_FOUND", "Job not found.")
    job = dict(row)
    job["is_archived"] = bool(row["is_archived"])
    job["skills"] = [dict(skill) for skill in db.execute(
        """SELECT id, catalog_skill_id, display_name, requirement_type, weight, version
           FROM job_skills WHERE job_id = ? ORDER BY rowid""", (job_id,)
    )]
    return job


def resolve_skills(db: sqlite3.Connection, skills):
    resolved = []
    for skill in skills:
        row = db.execute(
            "SELECT id, display_name FROM skill_catalog WHERE id = ?", (skill.catalog_skill_id,)
        ).fetchone()
        if not row:
            raise api_error(422, "VALIDATION_ERROR", "Select an existing catalog skill.")
        resolved.append((row, skill))
    return resolved


@router.get("")
def list_jobs(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    ids = db.execute("SELECT id FROM jobs ORDER BY created_at DESC, rowid DESC").fetchall()
    return [get_job(db, row["id"]) for row in ids]


@router.get("/saved")
def list_saved_jobs(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    return [get_job(db, job_id) for job_id in saved_job_ids(db, user["id"])]


@router.put("/{job_id}/saved", status_code=204)
def save_job(job_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    if not set_saved_job(db, user["id"], job_id, True):
        raise api_error(404, "NOT_FOUND", "Job not found.")
    return Response(status_code=204)


@router.delete("/{job_id}/saved", status_code=204)
def unsave_job(job_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    if not set_saved_job(db, user["id"], job_id, False):
        raise api_error(404, "NOT_FOUND", "Job not found.")
    return Response(status_code=204)


@router.post("", status_code=201)
def create_job(payload: JobInput, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    job_id = str(uuid.uuid4())
    with db:
        db.execute("BEGIN IMMEDIATE")
        skills = resolve_skills(db, payload.skills)
        db.execute(
            "INSERT INTO jobs (id, title, min_experience_years, max_experience_years, created_by) VALUES (?, ?, ?, ?, ?)",
            (job_id, payload.title, payload.min_experience_years, payload.max_experience_years, user["id"]),
        )
        db.executemany(
            """INSERT INTO job_skills
               (id, job_id, catalog_skill_id, display_name, normalized_name, requirement_type, weight)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(str(uuid.uuid4()), job_id, row["id"], row["display_name"], row["display_name"].casefold(),
              skill.requirement_type, skill.weight) for row, skill in skills],
        )
        record_audit(db, user["id"], "JOB_CREATED", job_id, {"fields": ["title", "requirements"]})
    return get_job(db, job_id)


@router.patch("/{job_id}")
def edit_job(job_id: str, payload: JobUpdate, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = get_job(db, job_id)
        if job["version"] != payload.expected_version:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        skills = resolve_skills(db, payload.skills)
        old_skills = {s["catalog_skill_id"]: s for s in job["skills"]}
        new_skills = {row["id"]: (row, skill) for row, skill in skills}
        changed = (
            [(s["catalog_skill_id"], s["requirement_type"], s["weight"]) for s in job["skills"]]
            != [(row["id"], skill.requirement_type, skill.weight) for row, skill in skills]
            or job["min_experience_years"] != payload.min_experience_years
            or job["max_experience_years"] != payload.max_experience_years
        )
        db.execute(
            """UPDATE jobs SET title = ?, min_experience_years = ?, max_experience_years = ?,
               requirements_revision = requirements_revision + ?, version = version + 1,
               updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (payload.title, payload.min_experience_years, payload.max_experience_years, int(changed), job_id),
        )
        for catalog_id, old in old_skills.items():
            if catalog_id not in new_skills:
                db.execute("DELETE FROM job_skills WHERE id = ?", (old["id"],))
            else:
                _, skill = new_skills[catalog_id]
                if old["requirement_type"] != skill.requirement_type or old["weight"] != skill.weight:
                    db.execute(
                        """UPDATE job_skills SET requirement_type = ?, weight = ?, version = version + 1
                           WHERE id = ?""",
                        (skill.requirement_type, skill.weight, old["id"]),
                    )
        for catalog_id, (row, skill) in new_skills.items():
            if catalog_id not in old_skills:
                db.execute(
                    """INSERT INTO job_skills
                       (id, job_id, catalog_skill_id, display_name, normalized_name, requirement_type, weight)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), job_id, catalog_id, row["display_name"],
                     row["display_name"].casefold(), skill.requirement_type, skill.weight),
                )
        fields = []
        if job["title"] != payload.title:
            fields.append("title")
        if changed:
            fields.append("requirements")
        record_audit(db, user["id"], "JOB_UPDATED", job_id, {"fields": fields})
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
        record_audit(db, user["id"], "JOB_DELETED", job_id)
    return Response(status_code=204)
