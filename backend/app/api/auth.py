import os
import sqlite3
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response

from ..schemas import AccessRequestInput, HRProfileUpdate, Login
from ..core.security import SESSION_SECONDS, new_session, password_hash
from ..db import (allowed_email_domains, authenticate_login_in_transaction, email_domain_allowed,
                  hr_identifiers_in_use, record_audit)
from .dependencies import get_db, require_hr, require_user
from .errors import api_error

router = APIRouter(prefix="/api/auth")
public_router = APIRouter(prefix="/api")


@public_router.post("/access-requests", status_code=202)
def request_access(payload: AccessRequestInput, db: sqlite3.Connection = Depends(get_db)):
    domains = allowed_email_domains()
    if not domains:
        raise api_error(503, "REQUESTS_UNAVAILABLE", "Access requests are unavailable.")
    if not all(email_domain_allowed(email, domains) for email in (payload.work_email, payload.manager_email)):
        raise api_error(422, "VALIDATION_ERROR", "Email domain is not allowed.")
    hashed = password_hash.hash(payload.password)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not hr_identifiers_in_use(db, payload.work_email, payload.employee_id):
            request_id = str(uuid.uuid4())
            db.execute(
                """INSERT INTO access_requests
                   (id, full_name, work_email, work_email_normalized, phone, employee_id,
                    employee_id_normalized, department, designation, manager_name, manager_email,
                    office_location, reason, password_hash, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)""",
                (request_id, payload.full_name, payload.work_email, payload.work_email.casefold(),
                 payload.phone, payload.employee_id, payload.employee_id.casefold(), payload.department,
                 payload.designation, payload.manager_name, payload.manager_email, payload.office_location,
                 payload.reason, hashed, datetime.now(timezone.utc).isoformat()),
            )
            record_audit(db, None, "HR_REQUEST_SUBMITTED", request_id)
    return {"message": "If your request is eligible, it will be reviewed by an administrator."}


def hr_profile(db: sqlite3.Connection, user_id: str) -> dict:
    row = db.execute(
        """SELECT u.id, u.login_name, u.real_name AS full_name, u.work_email, u.phone, u.employee_id,
                  u.department, u.designation, u.manager_name, u.manager_email, u.office_location,
                  r.reason, r.status AS request_status, r.created_at AS requested_at, r.decided_at
           FROM users u LEFT JOIN access_requests r ON r.approved_user_id = u.id AND r.status = 'Approved'
           WHERE u.id = ? AND u.role = 'hr'""", (user_id,),
    ).fetchone()
    if row is None:
        raise api_error(404, "NOT_FOUND", "HR profile not found.")
    return dict(row)


@public_router.get("/me/hr-profile")
def get_hr_profile(response: Response, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return hr_profile(db, user["id"])


@public_router.patch("/me/hr-profile")
def update_hr_profile(payload: HRProfileUpdate, response: Response, user=Depends(require_hr),
                      db: sqlite3.Connection = Depends(get_db)):
    updates = payload.model_dump(exclude_unset=True)
    assignments = ", ".join(f"{field} = ?" for field in updates)
    with db:
        db.execute(f"UPDATE users SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                   (*updates.values(), user["id"]))
    response.headers["Cache-Control"] = "no-store"
    return hr_profile(db, user["id"])


@router.post("/login")
def login(payload: Login, response: Response, db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        status, user = authenticate_login_in_transaction(db, payload.login_name.strip(), payload.password)
        if user is not None:
            session, xsrf = new_session(db, user["id"])
            record_audit(db, user["id"], "LOGIN_SUCCESS", user["id"])
    if status == "blocked":
        raise api_error(429, "LOGIN_BACKOFF", "Too many sign-in attempts. Try again later.")
    if user is None:
        raise api_error(401, "INVALID_CREDENTIALS", "Invalid credentials or inactive account.")
    secure = os.getenv("APP_ENV", "").lower() == "production"
    response.set_cookie("session", session, httponly=True, samesite="strict", secure=secure, max_age=SESSION_SECONDS)
    response.set_cookie("XSRF-TOKEN", xsrf, httponly=False, samesite="strict", secure=secure, max_age=SESSION_SECONDS)
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True,
            "default_theme": "system"}


@router.post("/logout")
def logout(request: Request, response: Response, user=Depends(require_user), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM sessions WHERE id = ?", (request.cookies.get("session"),))
    db.commit()
    secure = os.getenv("APP_ENV", "").lower() == "production"
    response.delete_cookie("session", secure=secure, samesite="strict")
    response.delete_cookie("XSRF-TOKEN", secure=secure, samesite="strict")
    return {"message": "Signed out."}


@router.get("/me")
def me(user=Depends(require_user), db: sqlite3.Connection = Depends(get_db)):
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True,
            "default_theme": "system"}
