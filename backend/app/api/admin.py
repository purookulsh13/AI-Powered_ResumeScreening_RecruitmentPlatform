import sqlite3
import uuid

from fastapi import APIRouter, Depends

from ..db import admin_jobs, set_job_archived
from ..schemas import HRCreate, HRUpdate, JobArchiveInput
from ..core.security import password_hash
from .dependencies import get_db, require_admin
from .errors import api_error

router = APIRouter(prefix="/api/admin")


@router.get("/jobs")
def list_admin_jobs(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return admin_jobs(db)


@router.patch("/jobs/{job_id}/archive")
def archive_job(job_id: str, payload: JobArchiveInput, user=Depends(require_admin),
                db: sqlite3.Connection = Depends(get_db)):
    result, job = set_job_archived(db, job_id, payload.is_archived, payload.expected_version)
    if result == "not_found":
        raise api_error(404, "NOT_FOUND", "Job not found.")
    if result == "stale":
        raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
    return job


@router.get("/hr-users")
def list_hr(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return [
        {"id": row["id"], "login_name": row["login_name"], "is_active": bool(row["is_active"])}
        for row in db.execute("SELECT id, login_name, is_active FROM users WHERE role = 'hr' ORDER BY login_name")
    ]


@router.post("/hr-users", status_code=201)
def add_hr(payload: HRCreate, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    name = payload.login_name.strip()
    if not name or not payload.password:
        raise api_error(422, "VALIDATION_ERROR", "Login name and password are required.")
    user_id = str(uuid.uuid4())
    try:
        with db:
            db.execute(
                "INSERT INTO users (id, login_name, password_hash, role, created_by) VALUES (?, ?, ?, 'hr', ?)",
                (user_id, name, password_hash.hash(payload.password), user["id"]),
            )
    except sqlite3.IntegrityError as exc:
        if db.execute("SELECT 1 FROM users WHERE login_name = ?", (name,)).fetchone():
            raise api_error(409, "LOGIN_IN_USE", "This login name is already in use.") from exc
        raise
    return {"id": user_id, "login_name": name, "is_active": True}


@router.patch("/hr-users/{user_id}")
def update_hr(user_id: str, payload: HRUpdate, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    with db:
        result = db.execute(
            "UPDATE users SET is_active = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND role = 'hr'",
            (int(payload.is_active), user_id),
        )
        if not result.rowcount:
            raise api_error(404, "NOT_FOUND", "HR account not found.")
    return {"id": user_id, "is_active": payload.is_active}
