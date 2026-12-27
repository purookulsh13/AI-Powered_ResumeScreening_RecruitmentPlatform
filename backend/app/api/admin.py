import sqlite3
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from ..db import (AUDIT_TARGETS, admin_jobs, admin_overview, admin_reports, allowed_email_domains,
                  audit_events, decide_access_request, email_domain_allowed, hired_report, hr_identifiers_in_use,
                  record_audit, set_job_archived)
from ..schemas import AccessDecision, HRUpdate, JobArchiveInput
from .dependencies import get_db, require_admin
from .errors import api_error

router = APIRouter(prefix="/api/admin")


@router.get("/access-requests")
def list_access_requests(response: Response, status: Literal["Pending", "Approved", "Rejected"] = "Pending",
                         user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        """SELECT id, full_name, work_email, phone, employee_id, department, designation,
                  manager_name, manager_email, office_location, reason, status, created_at,
                  decided_at, decided_by, approved_user_id
           FROM access_requests WHERE status = ? ORDER BY created_at DESC, rowid DESC""",
        (status,),
    ).fetchall()
    count = db.execute("SELECT COUNT(*) FROM access_requests WHERE status = 'Pending'").fetchone()[0]
    response.headers["Cache-Control"] = "no-store"
    return {"requests": [dict(row) for row in rows], "pending_count": count,
            "domains_configured": bool(allowed_email_domains())}


@router.post("/access-requests/{request_id}/decision")
def decide_request(request_id: str, payload: AccessDecision, user=Depends(require_admin),
                   db: sqlite3.Connection = Depends(get_db)):
    result = decide_access_request(db, request_id, payload.decision, user["id"])
    if result == "not_found":
        raise api_error(404, "NOT_FOUND", "Access request not found.")
    if result == "already_decided":
        raise api_error(409, "ALREADY_DECIDED", "This request has already been decided.")
    if result == "identifier_in_use":
        raise api_error(409, "IDENTIFIER_IN_USE", "An identifier is already in use.")
    return {"message": "Access request decision saved."}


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
               limit: int | None = Query(default=None, ge=1, le=101), offset: int = Query(default=0, ge=0),
               user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    if action and action not in AUDIT_TARGETS:
        raise api_error(422, "VALIDATION_ERROR", "Select a valid audit action.")
    if date_from and date_to and date_from > date_to:
        raise api_error(422, "VALIDATION_ERROR", "Start date must not be after end date.")
    if offset and limit is None:
        raise api_error(422, "VALIDATION_ERROR", "A limit is required with an offset.")
    return audit_events(db, actor_id, action, date_from.isoformat() if date_from else None,
                        date_to.isoformat() if date_to else None, limit, offset)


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
        {"id": row["id"], "login_name": row["login_name"], "real_name": row["real_name"],
         "role": "hr", "last_activity": row["last_activity"], "is_active": bool(row["is_active"]),
         **{field: row[field] for field in ("work_email", "phone", "employee_id", "department",
                                           "designation", "manager_name", "manager_email", "office_location")}}
        for row in db.execute("""SELECT u.id, u.login_name, u.real_name, u.is_active,
            u.work_email, u.phone, u.employee_id, u.department, u.designation, u.manager_name,
            u.manager_email, u.office_location,
            (SELECT MAX(a.created_at) FROM audit_events a WHERE a.actor_user_id = u.id) AS last_activity
            FROM users u WHERE u.role = 'hr' ORDER BY u.login_name""")
    ]


@router.patch("/hr-users/{user_id}")
def update_hr(user_id: str, payload: HRUpdate, user=Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT * FROM users WHERE id = ? AND role = 'hr'", (user_id,)).fetchone()
        if not current:
            raise api_error(404, "NOT_FOUND", "HR account not found.")
        active = payload.is_active if payload.is_active is not None else bool(current["is_active"])
        real_name = payload.real_name if payload.real_name is not None else current["real_name"]
        updates = payload.model_dump(exclude_unset=True)
        for field in ("work_email", "manager_email"):
            if field in updates and updates[field] != current[field]:
                domains = allowed_email_domains()
                if not domains:
                    raise api_error(503, "REQUESTS_UNAVAILABLE", "Email domains are not configured.")
                if not email_domain_allowed(updates[field], domains):
                    raise api_error(422, "VALIDATION_ERROR", "Email domain is not allowed.")
        if hr_identifiers_in_use(db, updates.get("work_email"), updates.get("employee_id"), exclude_user_id=user_id):
            raise api_error(409, "IDENTIFIER_IN_USE", "An identifier is already in use.")
        if "work_email" in updates:
            updates["work_email_normalized"] = updates["work_email"].casefold()
        if "employee_id" in updates:
            updates["employee_id_normalized"] = updates["employee_id"].casefold()
        assignments = ", ".join(f"{field} = ?" for field in updates)
        db.execute(f"UPDATE users SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                   (*updates.values(), user_id))
        if payload.is_active is not None and bool(current["is_active"]) != active:
            record_audit(db, user["id"], "HR_ACTIVATED" if payload.is_active else "HR_DEACTIVATED",
                         user_id, {"is_active": payload.is_active})
        if payload.real_name is not None and current["real_name"] != real_name:
            record_audit(db, user["id"], "HR_NAME_UPDATED", user_id)
        if any(field not in {"is_active", "real_name", "work_email_normalized", "employee_id_normalized"}
               and current[field] != value for field, value in updates.items()):
            record_audit(db, user["id"], "HR_PROFILE_UPDATED", user_id)
    return {"id": user_id, "is_active": active, "real_name": real_name}
