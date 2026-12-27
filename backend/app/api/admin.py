import sqlite3
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Response

from ..db import (AUDIT_TARGETS, admin_jobs, admin_notifications, admin_overview, admin_reports, audit_events, hired_report,
                  platform_settings, record_audit, set_job_archived, set_notification_read, set_platform_theme)
from ..schemas import HRCreate, HRUpdate, JobArchiveInput, NotificationReadInput, ThemeSettingInput
from ..core.security import SESSION_SECONDS, password_hash
from ..services.pdf_processing import MAX_PDF_BYTES
from .dependencies import get_db, require_admin
from .errors import api_error

router = APIRouter(prefix="/api/admin")


@router.get("/notifications")
def list_notifications(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return admin_notifications(db, user["id"])


@router.patch("/notifications/{notification_id}")
def update_notification(notification_id: str, payload: NotificationReadInput, user=Depends(require_admin),
                        db: sqlite3.Connection = Depends(get_db)):
    notification = set_notification_read(db, user["id"], notification_id, payload.is_read)
    if notification is None:
        raise api_error(404, "NOT_FOUND", "Notification not found.")
    return notification


@router.get("/settings")
def read_settings(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return {**platform_settings(db), "session_seconds": SESSION_SECONDS, "upload_limit_bytes": MAX_PDF_BYTES}


@router.patch("/settings")
def update_settings(payload: ThemeSettingInput, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    result, settings = set_platform_theme(db, payload.default_theme, payload.expected_version, user["id"])
    if result == "stale":
        raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
    if settings is None:
        raise RuntimeError("Platform settings update failed")
    return {**settings, "session_seconds": SESSION_SECONDS, "upload_limit_bytes": MAX_PDF_BYTES}


@router.get("/overview")
def overview(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return admin_overview(db)


@router.get("/reports")
def reports(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN")
        return admin_reports(db)


@router.get("/reports/hired")
def hired_list(response: Response, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    result = hired_report(db, user["id"])
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/audit")
def list_audit(actor_id: str | None = None, action: str | None = None,
               date_from: date | None = None, date_to: date | None = None,
               user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    if action and action not in AUDIT_TARGETS:
        raise api_error(422, "VALIDATION_ERROR", "Select a valid audit action.")
    if date_from and date_to and date_from > date_to:
        raise api_error(422, "VALIDATION_ERROR", "Start date must not be after end date.")
    return audit_events(db, actor_id, action, date_from.isoformat() if date_from else None,
                        date_to.isoformat() if date_to else None)


@router.get("/jobs")
def list_admin_jobs(user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    return admin_jobs(db)


@router.patch("/jobs/{job_id}/archive")
def archive_job(job_id: str, payload: JobArchiveInput, user=Depends(require_admin),
                db: sqlite3.Connection = Depends(get_db)):
    result, job = set_job_archived(db, job_id, payload.is_archived, payload.expected_version, user["id"])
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
            record_audit(db, user["id"], "HR_CREATED", user_id, {"is_active": True})
    except sqlite3.IntegrityError as exc:
        if db.execute("SELECT 1 FROM users WHERE login_name = ?", (name,)).fetchone():
            raise api_error(409, "LOGIN_IN_USE", "This login name is already in use.") from exc
        raise
    return {"id": user_id, "login_name": name, "is_active": True}


@router.patch("/hr-users/{user_id}")
def update_hr(user_id: str, payload: HRUpdate, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT is_active FROM users WHERE id = ? AND role = 'hr'", (user_id,)).fetchone()
        if not current:
            raise api_error(404, "NOT_FOUND", "HR account not found.")
        result = db.execute(
            "UPDATE users SET is_active = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND role = 'hr'",
            (int(payload.is_active), user_id),
        )
        if not result.rowcount:
            raise api_error(404, "NOT_FOUND", "HR account not found.")
        if bool(current["is_active"]) != payload.is_active:
            record_audit(db, user["id"], "HR_ACTIVATED" if payload.is_active else "HR_DEACTIVATED",
                         user_id, {"is_active": payload.is_active})
    return {"id": user_id, "is_active": payload.is_active}
