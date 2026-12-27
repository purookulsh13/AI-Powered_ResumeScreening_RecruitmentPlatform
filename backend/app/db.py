import os
import json
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from .core.security import password_hash
from .models import SCHEMA
from .services.skills import ambiguous_aliases, migrate_skills

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

AUDIT_TARGETS = {
    "LOGIN_SUCCESS": "user", "LOGIN_FAILED": "user", "LOGIN_BLOCKED": "user",
    "HR_CREATED": "user", "HR_ACTIVATED": "user", "HR_DEACTIVATED": "user", "HR_NAME_UPDATED": "user",
    "HR_PROFILE_UPDATED": "user", "HR_REQUEST_SUBMITTED": "access_request",
    "HR_REQUEST_APPROVED": "access_request", "HR_REQUEST_REJECTED": "access_request",
    "JOB_CREATED": "job", "JOB_UPDATED": "job", "JOB_DELETED": "job",
    "JOB_ARCHIVED": "job", "JOB_RESTORED": "job",
    "RESUME_UPLOADED": "application", "STATUS_CHANGED": "application",
    "SETTINGS_UPDATED": "settings", "HIRED_LIST_VIEWED": "report",
}
AUDIT_STATUSES = {"New", "In Review", "Shortlisted", "Interview", "Offer", "Hired", "Not Proceeding"}


def record_audit(connection: sqlite3.Connection, actor_id: str | None, action: str,
                 target_id: str | None, changes: dict | None = None) -> str:
    changes = changes or {}
    fixed = {
        "HR_CREATED": {"is_active": True}, "HR_ACTIVATED": {"is_active": True},
        "HR_DEACTIVATED": {"is_active": False}, "JOB_ARCHIVED": {"is_archived": True},
        "JOB_RESTORED": {"is_archived": False},
    }
    if action not in AUDIT_TARGETS:
        raise ValueError("Invalid audit action")
    if action in fixed:
        valid = changes == fixed[action]
    elif action == "JOB_CREATED":
        valid = changes in ({"fields": ["title", "requirements"]},
                            {"fields": ["title", "requirements", "vacancies"]})
    elif action == "JOB_UPDATED":
        fields = changes.get("fields")
        valid = (set(changes) == {"fields"} and isinstance(fields, list)
                 and len(set(fields)) == len(fields)
                 and all(field in {"title", "requirements", "vacancies"} for field in fields))
    elif action == "STATUS_CHANGED":
        valid = (set(changes) == {"old_status", "new_status"}
                 and changes["old_status"] in AUDIT_STATUSES and changes["new_status"] in AUDIT_STATUSES)
    elif action == "SETTINGS_UPDATED":
        valid = set(changes) == {"default_theme"} and changes["default_theme"] in {"light", "dark", "system"}
    else:
        valid = not changes
    if not valid:
        raise ValueError("Invalid audit change metadata")
    event_id = str(uuid.uuid4())
    connection.execute(
        """INSERT INTO audit_events (id, actor_user_id, action, target_type, target_id, changes_json, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (event_id, actor_id, action, AUDIT_TARGETS[action], target_id,
         json.dumps(changes), datetime.now(timezone.utc).isoformat()),
    )
    return event_id


def notify_admins(connection: sqlite3.Connection, event_id: str, kind: str) -> None:
    if kind not in {"ACCOUNT_CHANGED", "LOGIN_BACKOFF"}:
        raise ValueError("Invalid notification kind")
    now = datetime.now(timezone.utc).isoformat()
    admins = connection.execute("SELECT id FROM users WHERE role = 'admin'").fetchall()
    connection.executemany(
        """INSERT INTO notifications (id, recipient_user_id, event_id, kind, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        [(str(uuid.uuid4()), admin["id"], event_id, kind, now) for admin in admins],
    )


def admin_notifications(connection: sqlite3.Connection, user_id: str,
                        notification_id: str | None = None) -> list[dict]:
    rows = connection.execute(
        """SELECT n.id, n.kind, n.created_at, n.read_at, a.action AS event_action,
                  a.actor_user_id, a.target_id
           FROM notifications n JOIN audit_events a ON a.id = n.event_id
           WHERE n.recipient_user_id = ? AND (? IS NULL OR n.id = ?)
           ORDER BY n.created_at DESC, n.rowid DESC""",
        (user_id, notification_id, notification_id),
    )
    return [{**{key: row[key] for key in row.keys() if key != "read_at"},
             "is_read": row["read_at"] is not None} for row in rows]


def set_notification_read(connection: sqlite3.Connection, user_id: str, notification_id: str,
                          is_read: bool) -> dict | None:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        result = connection.execute(
            """UPDATE notifications SET read_at = CASE WHEN ? THEN COALESCE(read_at, ?) ELSE NULL END
               WHERE id = ? AND recipient_user_id = ?""",
            (int(is_read), datetime.now(timezone.utc).isoformat(), notification_id, user_id),
        )
        if not result.rowcount:
            return None
        return admin_notifications(connection, user_id, notification_id)[0]


def audit_events(connection: sqlite3.Connection, actor_id: str | None, action: str | None,
                 date_from: str | None, date_to: str | None, limit: int | None = None,
                 offset: int = 0, actions: tuple[str, ...] | None = None) -> list[dict]:
    clauses, values = [], []
    if actor_id:
        clauses.append("(actor_user_id = ? OR (target_type = 'user' AND target_id = ?))")
        values.extend([actor_id, actor_id])
    if action:
        clauses.append("action = ?")
        values.append(action)
    if actions:
        clauses.append("action IN (" + ",".join("?" for _ in actions) + ")")
        values.extend(actions)
    if date_from:
        clauses.append("date(audit_events.created_at) >= ?")
        values.append(date_from)
    if date_to:
        clauses.append("date(audit_events.created_at) <= ?")
        values.append(date_to)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    limit_clause = ""
    if limit is not None:
        limit_clause = " LIMIT ? OFFSET ?"
        values.extend([limit, offset])
    rows = connection.execute(
        "SELECT audit_events.id, actor_user_id, action, target_type, target_id, changes_json, audit_events.created_at, "
        "actor.real_name AS actor_name, target.real_name AS target_name, "
        "COALESCE(job.title, app_job.title) AS job_title, ref.number AS application_number "
        "FROM audit_events LEFT JOIN users actor ON actor.id = actor_user_id "
        "LEFT JOIN users target ON target_type = 'user' AND target.id = target_id "
        "LEFT JOIN jobs job ON target_type = 'job' AND job.id = target_id "
        "LEFT JOIN applications app ON target_type = 'application' AND app.id = target_id "
        "LEFT JOIN jobs app_job ON app_job.id = app.job_id "
        "LEFT JOIN application_references ref ON ref.application_id = app.id" +
        where + " ORDER BY audit_events.rowid DESC" + limit_clause, values,
    ).fetchall()
    labels = {
        "LOGIN_SUCCESS": "Signed in", "LOGIN_FAILED": "Sign-in failed", "LOGIN_BLOCKED": "Sign-in blocked",
        "HR_CREATED": "Created HR account", "HR_ACTIVATED": "Activated HR account",
        "HR_DEACTIVATED": "Deactivated HR account", "HR_NAME_UPDATED": "Updated HR name",
        "HR_PROFILE_UPDATED": "Updated HR profile", "HR_REQUEST_SUBMITTED": "Requested HR access",
        "HR_REQUEST_APPROVED": "Approved HR access", "HR_REQUEST_REJECTED": "Rejected HR access",
        "JOB_CREATED": "Created job", "JOB_UPDATED": "Updated job", "JOB_DELETED": "Deleted job",
        "JOB_ARCHIVED": "Archived job", "JOB_RESTORED": "Restored job",
        "RESUME_UPLOADED": "Uploaded application", "STATUS_CHANGED": "Changed status",
        "SETTINGS_UPDATED": "Changed settings", "HIRED_LIST_VIEWED": "Viewed hired list",
    }
    result = []
    for row in rows:
        changes = json.loads(row["changes_json"])
        item = "Unavailable"
        if row["action"] in {"LOGIN_FAILED", "LOGIN_BLOCKED"}:
            item = "Unavailable"
        elif row["target_type"] == "user":
            item = row["target_name"] or "Name unavailable"
        elif row["target_type"] == "job":
            item = row["job_title"] or "Unavailable"
        elif row["target_type"] == "application" and row["application_number"] and row["job_title"]:
            item = f"Application #{row['application_number']} – {row['job_title']}"
        elif row["target_type"] == "report":
            item = "Hired list"
        elif row["target_type"] == "access_request":
            item = "HR access request"
        elif row["target_type"] == "settings":
            item = "Settings"
        detail = "—"
        if row["action"] == "STATUS_CHANGED":
            old, new = changes.get("old_status"), changes.get("new_status")
            if old in AUDIT_STATUSES and new in AUDIT_STATUSES:
                detail = f"Changed status: {old} → {new}"
        elif row["action"] in {"HR_ACTIVATED", "HR_DEACTIVATED", "HR_CREATED"}:
            detail = "Active" if row["action"] != "HR_DEACTIVATED" else "Inactive"
        elif row["action"] in {"JOB_ARCHIVED", "JOB_RESTORED"}:
            detail = "Archived" if row["action"] == "JOB_ARCHIVED" else "Active"
        elif row["action"] == "HR_NAME_UPDATED":
            detail = "Real name updated"
        elif row["action"] in {"JOB_CREATED", "JOB_UPDATED"}:
            fields = changes.get("fields")
            names = {"title": "job title", "requirements": "requirements", "vacancies": "vacancies"}
            if isinstance(fields, list):
                safe_fields = [names[field] for field in fields if isinstance(field, str) and field in names]
                if safe_fields:
                    detail = "Changed: " + ", ".join(safe_fields)
        result.append({
            **{key: row[key] for key in ("id", "actor_user_id", "action", "target_type", "target_id", "created_at")},
            "changes": changes, "person": row["actor_name"] or "Name unavailable",
            "action_label": labels.get(row["action"], "Activity"), "item": item, "change_label": detail,
        })
    return result


def admin_overview(connection: sqlite3.Connection) -> dict:
    counts = connection.execute(
        """SELECT
             (SELECT COUNT(*) FROM users WHERE role = 'hr' AND is_active = 1) AS active_hr,
             (SELECT COUNT(*) FROM users WHERE role = 'hr' AND is_active = 0) AS inactive_hr,
             (SELECT COUNT(*) FROM jobs) AS jobs,
             (SELECT COUNT(*) FROM applications) AS applications"""
    ).fetchone()
    people = connection.execute(
        """SELECT u.id, u.real_name, COUNT(DISTINCT a.candidate_id) AS candidate_count
           FROM users u LEFT JOIN applications a ON a.uploaded_by = u.id
           WHERE u.role = 'hr' GROUP BY u.id ORDER BY u.real_name, u.login_name"""
    )
    actions = ("JOB_CREATED", "JOB_UPDATED", "JOB_DELETED", "JOB_ARCHIVED", "JOB_RESTORED",
               "RESUME_UPLOADED", "HR_CREATED", "HR_ACTIVATED", "HR_DEACTIVATED", "HR_NAME_UPDATED")
    return {"counts": dict(counts), "hr_candidates": [dict(row) for row in people],
            "recent_activity": audit_events(connection, None, None, None, None, 5, actions=actions)}


def admin_reports(connection: sqlite3.Connection) -> dict:
    jobs = connection.execute(
        "SELECT date(created_at) AS day, COUNT(*) AS count FROM jobs GROUP BY date(created_at) ORDER BY day"
    )
    applications = connection.execute(
        "SELECT date(created_at) AS day, COUNT(*) AS count FROM applications GROUP BY date(created_at) ORDER BY day"
    )
    activity = connection.execute(
        """SELECT u.id AS user_id, u.login_name, COUNT(a.id) AS count
           FROM users u LEFT JOIN audit_events a ON a.actor_user_id = u.id
           WHERE u.role = 'hr' GROUP BY u.id, u.login_name ORDER BY u.login_name"""
    )
    unknown = connection.execute(
        """SELECT (SELECT COUNT(*) FROM jobs WHERE created_by IS NULL) AS jobs,
                  (SELECT COUNT(*) FROM applications WHERE uploaded_by IS NULL) AS applications"""
    ).fetchone()
    recruitment = connection.execute(
        """SELECT u.id AS user_id, u.login_name,
                  (SELECT COUNT(*) FROM jobs j WHERE j.created_by = u.id) AS jobs_created,
                  (SELECT COUNT(*) FROM applications a WHERE a.uploaded_by = u.id) AS uploads,
                  (SELECT COUNT(*) FROM application_reviews r WHERE r.hr_user_id = u.id) AS reviews,
                  (SELECT COUNT(*) FROM applications a
                   WHERE a.status = 'Hired' AND u.id = (
                       SELECT h.changed_by FROM application_status_history h
                       WHERE h.application_id = a.id AND h.new_status = 'Hired'
                       ORDER BY h.rowid DESC LIMIT 1
                   )) AS current_hires
           FROM users u WHERE u.role = 'hr' ORDER BY u.login_name"""
    )
    unknown_hires = connection.execute(
        """SELECT COUNT(*) FROM applications a WHERE a.status = 'Hired' AND NOT EXISTS (
               SELECT 1 FROM application_status_history h JOIN users u ON u.id = h.changed_by AND u.role = 'hr'
               WHERE h.id = (SELECT latest.id FROM application_status_history latest
                             WHERE latest.application_id = a.id AND latest.new_status = 'Hired'
                             ORDER BY latest.rowid DESC LIMIT 1)
           )"""
    ).fetchone()[0]
    return {"jobs_per_day": [dict(row) for row in jobs],
            "applications_per_day": [dict(row) for row in applications],
            "hr_activity": [dict(row) for row in activity], "unknown_attribution": dict(unknown),
            "hr_recruitment": [dict(row) for row in recruitment], "unknown_hire_attribution": unknown_hires}


def hired_report(connection: sqlite3.Connection, actor_id: str) -> list[dict]:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            """SELECT c.email_display, j.title AS job_title, e.data_json, f.corrected_values,
                      u.login_name AS marked_hired_by, h.changed_at AS hired_at
               FROM applications a JOIN candidates c ON c.id = a.candidate_id
               JOIN jobs j ON j.id = a.job_id
               LEFT JOIN resumes r ON r.application_id = a.id
               LEFT JOIN field_corrections f ON f.application_id = a.id
               LEFT JOIN extraction_results e ON e.id = (
                   SELECT id FROM extraction_results WHERE resume_id = r.id ORDER BY rowid DESC LIMIT 1
               )
               LEFT JOIN application_status_history h ON h.id = (
                   SELECT id FROM application_status_history
                   WHERE application_id = a.id AND new_status = 'Hired' ORDER BY rowid DESC LIMIT 1
               )
               LEFT JOIN users u ON u.id = h.changed_by AND u.role = 'hr'
               WHERE a.status = 'Hired' ORDER BY a.created_at DESC, a.rowid DESC"""
        ).fetchall()
        result = []
        for row in rows:
            original = json.loads(row["data_json"] or "{}")
            corrections = json.loads(row["corrected_values"] or "{}")
            name = {**original, **corrections}.get("name")
            if name is not None and not isinstance(name, str):
                raise ValueError("Invalid candidate name")
            result.append({
                "name": name.strip() or None if name is not None else None,
                "email": row["email_display"] or None,
                "job": row["job_title"],
                "marked_hired_by": row["marked_hired_by"],
                "hired_at": row["hired_at"],
            })
        record_audit(connection, actor_id, "HIRED_LIST_VIEWED", None)
    return result


def recruitment_analytics(connection: sqlite3.Connection, user_id: str) -> dict:
    jobs = connection.execute("SELECT COUNT(*) FROM jobs WHERE created_by = ?", (user_id,)).fetchone()[0]
    applications = connection.execute(
        "SELECT COUNT(*) FROM applications WHERE uploaded_by = ?", (user_id,)
    ).fetchone()[0]
    no_uploads = connection.execute(
        """SELECT COUNT(*) FROM jobs j WHERE j.created_by = ? AND NOT EXISTS
           (SELECT 1 FROM applications a WHERE a.job_id = j.id AND a.uploaded_by = ?)""",
        (user_id, user_id),
    ).fetchone()[0]
    by_status = {status: 0 for status in AUDIT_STATUSES}
    for row in connection.execute(
        "SELECT status, COUNT(*) AS count FROM applications WHERE uploaded_by = ? GROUP BY status", (user_id,)
    ):
        by_status[row["status"]] = row["count"]
    by_job = connection.execute(
        "SELECT job_id, COUNT(*) AS count FROM applications WHERE uploaded_by = ? GROUP BY job_id ORDER BY job_id",
        (user_id,),
    )
    recent = connection.execute(
        "SELECT id FROM applications WHERE uploaded_by = ? ORDER BY created_at DESC, rowid DESC LIMIT 5",
        (user_id,),
    )
    reviews = connection.execute(
        "SELECT COUNT(*) FROM application_reviews WHERE hr_user_id = ?", (user_id,)
    ).fetchone()[0]
    pending = connection.execute(
        """SELECT COUNT(*) FROM applications a WHERE a.uploaded_by = ? AND NOT EXISTS
           (SELECT 1 FROM application_reviews r WHERE r.application_id = a.id AND r.hr_user_id = ?)""",
        (user_id, user_id),
    ).fetchone()[0]
    status_changes = connection.execute(
        "SELECT COUNT(*) FROM application_status_history WHERE changed_by = ?", (user_id,)
    ).fetchone()[0]
    activity = connection.execute(
        """SELECT kind, target_id, job_title, old_status, new_status,
                  strftime('%Y-%m-%dT%H:%M:%fZ', occurred_at) AS occurred_at
           FROM (
               SELECT 'job_created' AS kind, j.id AS target_id, j.title AS job_title,
                      NULL AS old_status, NULL AS new_status, j.created_at AS occurred_at
               FROM jobs j WHERE j.created_by = ?
               UNION ALL
               SELECT 'resume_uploaded', a.id, j.title, NULL, NULL, a.created_at
               FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.uploaded_by = ?
               UNION ALL
               SELECT 'status_changed', a.id, j.title, h.old_status, h.new_status, h.changed_at
               FROM application_status_history h JOIN applications a ON a.id = h.application_id
               JOIN jobs j ON j.id = a.job_id WHERE h.changed_by = ?
               UNION ALL
               SELECT 'reviewed', a.id, j.title, NULL, NULL, r.first_reviewed_at
               FROM application_reviews r JOIN applications a ON a.id = r.application_id
               JOIN jobs j ON j.id = a.job_id WHERE r.hr_user_id = ?
           )
           ORDER BY julianday(occurred_at) DESC, kind, target_id LIMIT 10""",
        (user_id, user_id, user_id, user_id),
    )
    return {"jobs": jobs, "applications": applications, "jobs_without_my_uploads": no_uploads,
            "applications_by_status": by_status, "applications_by_job": [dict(row) for row in by_job],
            "recent_application_ids": [row["id"] for row in recent], "reviews": reviews,
            "pending_reviews": pending, "status_changes": status_changes,
            "recent_activity": [dict(row) for row in activity]}


def record_application_review(connection: sqlite3.Connection, application_id: str, user_id: str) -> bool:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if not connection.execute("SELECT 1 FROM applications WHERE id = ?", (application_id,)).fetchone():
            return False
        connection.execute(
            """INSERT INTO application_reviews (application_id, hr_user_id, first_reviewed_at)
               VALUES (?, ?, ?) ON CONFLICT(application_id, hr_user_id) DO NOTHING""",
            (application_id, user_id, datetime.now(timezone.utc).isoformat()),
        )
    return True


def dashboard_data(connection: sqlite3.Connection, user_id: str) -> dict:
    analytics = recruitment_analytics(connection, user_id)
    rows = connection.execute(
        """SELECT a.id, a.status, j.title AS job_title, f.corrected_values, e.data_json
           FROM applications a JOIN jobs j ON j.id = a.job_id
           LEFT JOIN resumes r ON r.application_id = a.id
           LEFT JOIN field_corrections f ON f.application_id = a.id
           LEFT JOIN extraction_results e ON e.id = (
               SELECT id FROM extraction_results WHERE resume_id = r.id ORDER BY rowid DESC LIMIT 1
           )
           WHERE a.uploaded_by = ? ORDER BY a.created_at DESC, a.rowid DESC LIMIT 5""",
        (user_id,),
    )
    recent = []
    for row in rows:
        original = json.loads(row["data_json"] or "{}")
        corrections = json.loads(row["corrected_values"] or "{}")
        name = {**original, **corrections}.get("name") or "Unnamed candidate"
        recent.append({"id": row["id"], "name": name, "job_title": row["job_title"], "status": row["status"]})
    return {"jobs": analytics["jobs"], "applications_by_status": analytics["applications_by_status"],
            "recent_applications": recent}


def database_path() -> Path:
    value = os.getenv("DATABASE_PATH", "backend/data/screening.db")
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def allowed_email_domains() -> set[str]:
    return {domain.strip().casefold() for domain in os.getenv("ALLOWED_EMAIL_DOMAINS", "").split(",")
            if domain.strip()}


def email_domain_allowed(email: str, domains: set[str]) -> bool:
    return email.rsplit("@", 1)[-1].casefold() in domains


def hr_identifiers_in_use(connection: sqlite3.Connection, email: str | None, employee_id: str | None,
                          exclude_user_id: str | None = None, exclude_request_id: str | None = None) -> bool:
    normalized_email = email.casefold() if email else None
    normalized_employee = employee_id.casefold() if employee_id else None
    user = connection.execute(
        """SELECT 1 FROM users WHERE (? IS NULL OR id != ?) AND
           ((? IS NOT NULL AND work_email_normalized = ?)
            OR (? IS NOT NULL AND employee_id_normalized = ?)) LIMIT 1""",
        (exclude_user_id, exclude_user_id, normalized_email, normalized_email,
         normalized_employee, normalized_employee),
    ).fetchone()
    login_conflict = normalized_email is not None and any(
        row["login_name"].casefold() == normalized_email
        for row in connection.execute("SELECT login_name FROM users WHERE ? IS NULL OR id != ?",
                                      (exclude_user_id, exclude_user_id))
    )
    request = connection.execute(
        """SELECT 1 FROM access_requests WHERE status = 'Pending' AND (? IS NULL OR id != ?) AND
           ((? IS NOT NULL AND work_email_normalized = ?)
            OR (? IS NOT NULL AND employee_id_normalized = ?)) LIMIT 1""",
        (exclude_request_id, exclude_request_id, normalized_email, normalized_email,
         normalized_employee, normalized_employee),
    ).fetchone()
    return user is not None or login_conflict or request is not None


def record_access_request_attempt(connection: sqlite3.Connection, peer: str) -> bool:
    now = time.time()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM access_request_attempts WHERE attempted_at <= ?", (now - 600,))
        connection.execute("INSERT INTO access_request_attempts (peer, attempted_at) VALUES (?, ?)", (peer, now))
        count = connection.execute(
            "SELECT COUNT(*) FROM access_request_attempts WHERE peer = ?", (peer,)
        ).fetchone()[0]
    return count <= 5


def decide_access_request(connection: sqlite3.Connection, request_id: str, decision: str,
                          actor_id: str) -> str:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        request = connection.execute("SELECT * FROM access_requests WHERE id = ?", (request_id,)).fetchone()
        if request is None:
            return "not_found"
        if request["status"] != "Pending":
            return "already_decided"
        user_id = None
        if decision == "Approve":
            if hr_identifiers_in_use(connection, request["work_email"], request["employee_id"],
                                     exclude_request_id=request_id):
                return "identifier_in_use"
            user_id = str(uuid.uuid4())
            connection.execute(
                """INSERT INTO users
                   (id, login_name, password_hash, role, is_active, created_by, real_name, work_email,
                    work_email_normalized, phone, employee_id, employee_id_normalized, department,
                    designation, manager_name, manager_email, office_location)
                   VALUES (?, ?, ?, 'hr', 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, request["work_email"], request["password_hash"], actor_id, request["full_name"],
                 request["work_email"], request["work_email_normalized"], request["phone"], request["employee_id"],
                 request["employee_id_normalized"], request["department"], request["designation"],
                 request["manager_name"], request["manager_email"], request["office_location"]),
            )
            record_audit(connection, actor_id, "HR_CREATED", user_id, {"is_active": True})
        status = "Approved" if decision == "Approve" else "Rejected"
        connection.execute(
            """UPDATE access_requests SET status = ?, password_hash = NULL, decided_at = ?,
               decided_by = ?, approved_user_id = ? WHERE id = ?""",
            (status, datetime.now(timezone.utc).isoformat(), actor_id, user_id, request_id),
        )
        record_audit(connection, actor_id,
                     "HR_REQUEST_APPROVED" if decision == "Approve" else "HR_REQUEST_REJECTED", request_id)
        return "decided"


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(path: Path) -> None:
    with closing(connect(path)) as connection, connection:
        connection.executescript(SCHEMA)
        connection.execute("BEGIN IMMEDIATE")
        migrate_skills(connection)
        if "real_name" not in {row["name"] for row in connection.execute("PRAGMA table_info(users)")}:
            connection.execute("ALTER TABLE users ADD COLUMN real_name TEXT")
        user_columns = {row["name"] for row in connection.execute("PRAGMA table_info(users)")}
        for column in ("work_email", "work_email_normalized", "employee_id", "employee_id_normalized",
                       "phone", "department", "designation", "manager_name", "manager_email", "office_location"):
            if column not in user_columns:
                connection.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_work_email_unique ON users(work_email_normalized)")
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_employee_id_unique ON users(employee_id_normalized)")
        connection.execute("""CREATE TABLE IF NOT EXISTS application_references (
            number INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id TEXT NOT NULL UNIQUE REFERENCES applications(id) ON DELETE CASCADE
        )""")
        connection.execute("""INSERT INTO application_references (application_id)
            SELECT a.id FROM applications a WHERE NOT EXISTS (
                SELECT 1 FROM application_references r WHERE r.application_id = a.id
            ) ORDER BY a.rowid""")
        connection.execute("""CREATE TRIGGER IF NOT EXISTS applications_assign_reference
            AFTER INSERT ON applications BEGIN
                INSERT INTO application_references (application_id) VALUES (NEW.id);
            END""")
        connection.execute("INSERT OR IGNORE INTO platform_settings (id, default_theme) VALUES (1, 'system')")
        job_columns = {row["name"] for row in connection.execute("PRAGMA table_info(jobs)")}
        if "created_by" not in job_columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN created_by TEXT REFERENCES users(id)")
        if "is_archived" not in job_columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN is_archived INTEGER NOT NULL DEFAULT 0 CHECK(is_archived IN (0, 1))")
        if "vacancies" not in job_columns:
            connection.execute(
                "ALTER TABLE jobs ADD COLUMN vacancies INTEGER "
                "CHECK(vacancies IS NULL OR (typeof(vacancies) = 'integer' AND vacancies > 0))"
            )
        application_columns = {row["name"] for row in connection.execute("PRAGMA table_info(applications)")}
        if "uploaded_by" not in application_columns:
            connection.execute("ALTER TABLE applications ADD COLUMN uploaded_by TEXT REFERENCES users(id)")
        history_columns = {row["name"] for row in connection.execute("PRAGMA table_info(application_status_history)")}
        if "reason" not in history_columns:
            connection.execute("ALTER TABLE application_status_history ADD COLUMN reason TEXT")
        if "format" not in {row["name"] for row in connection.execute("PRAGMA table_info(summaries)")}:
            connection.execute("ALTER TABLE summaries ADD COLUMN format TEXT NOT NULL DEFAULT 'legacy_ai'")


def platform_settings(connection: sqlite3.Connection) -> dict:
    row = connection.execute("SELECT default_theme, version FROM platform_settings WHERE id = 1").fetchone()
    if not row:
        raise RuntimeError("Platform settings missing")
    return dict(row)


def set_platform_theme(connection: sqlite3.Connection, theme: str, expected_version: int,
                       actor_id: str) -> tuple[str, dict | None]:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        settings = platform_settings(connection)
        if settings["version"] != expected_version:
            return "stale", None
        if settings["default_theme"] != theme:
            connection.execute(
                "UPDATE platform_settings SET default_theme = ?, version = version + 1 WHERE id = 1", (theme,)
            )
            record_audit(connection, actor_id, "SETTINGS_UPDATED", None, {"default_theme": theme})
        return "updated", platform_settings(connection)


def admin_jobs(connection: sqlite3.Connection, job_id: str | None = None) -> list[dict]:
    rows = connection.execute(
        """SELECT j.id, j.title, j.created_by, u.login_name AS creator_login,
                  j.is_archived, j.version, j.vacancies,
                  (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id) AS application_count,
                  (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status = 'Hired') AS hired_count
           FROM jobs j LEFT JOIN users u ON u.id = j.created_by
           WHERE (? IS NULL OR j.id = ?) ORDER BY j.created_at DESC, j.rowid DESC""",
        (job_id, job_id),
    )
    return [{**dict(row), "is_archived": bool(row["is_archived"])} for row in rows]


def set_job_archived(connection: sqlite3.Connection, job_id: str, archived: bool,
                     expected_version: int, actor_id: str) -> tuple[str, dict | None]:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT version, is_archived FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return "not_found", None
        if row["version"] != expected_version:
            return "stale", None
        if bool(row["is_archived"]) != archived:
            connection.execute(
                "UPDATE jobs SET is_archived = ?, version = version + 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (int(archived), job_id),
            )
            record_audit(connection, actor_id, "JOB_ARCHIVED" if archived else "JOB_RESTORED",
                         job_id, {"is_archived": archived})
        return "updated", admin_jobs(connection, job_id)[0]


def job_archive_state(connection: sqlite3.Connection, job_id: str) -> bool | None:
    row = connection.execute("SELECT is_archived FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return bool(row["is_archived"]) if row else None


def authenticate_login(connection: sqlite3.Connection, name: str, password: str) -> tuple[str, sqlite3.Row | None]:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        now = time.time()
        user = connection.execute("SELECT * FROM users WHERE login_name = ?", (name,)).fetchone()
        if not user:
            user = connection.execute("SELECT * FROM users WHERE work_email_normalized = ?",
                                      (name.casefold(),)).fetchone()
        backoff_name = user["login_name"] if user else name
        attempt = connection.execute("SELECT failures, blocked_until FROM login_backoff WHERE login_name = ?",
                                     (backoff_name,)).fetchone()
        if attempt and attempt["blocked_until"] is not None:
            if attempt["blocked_until"] > now:
                record_audit(connection, None, "LOGIN_BLOCKED", user["id"] if user else None)
                return "blocked", None
            connection.execute("DELETE FROM login_backoff WHERE login_name = ?", (backoff_name,))
            attempt = None
        if not user or not user["is_active"] or not password_hash.verify(password, user["password_hash"]):
            failures = (attempt["failures"] if attempt else 0) + 1
            connection.execute(
                """INSERT INTO login_backoff (login_name, failures, blocked_until) VALUES (?, ?, ?)
                   ON CONFLICT(login_name) DO UPDATE SET failures = excluded.failures,
                       blocked_until = excluded.blocked_until""",
                (backoff_name, failures, now + 600 if failures >= 5 else None),
            )
            record_audit(connection, None, "LOGIN_FAILED", user["id"] if user else None)
            return "invalid", None
        connection.execute("DELETE FROM login_backoff WHERE login_name = ?", (backoff_name,))
        return "ok", user


def change_application_status(connection: sqlite3.Connection, application_id: str,
                              status: str, expected_version: int, user_id: str,
                              confirmed: bool | None = None, reason: str | None = None) -> str:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        current = connection.execute(
            "SELECT status, version FROM applications WHERE id = ?", (application_id,)
        ).fetchone()
        if not current:
            return "not_found"
        if current["version"] != expected_version:
            return "stale"
        if current["status"] == status:
            return "unchanged"
        if status == "Not Proceeding":
            if not confirmed:
                return "confirmation_required"
            if not reason or not reason.strip():
                return "reason_required"
            reason = reason.strip()
        else:
            reason = None
        changed_at = datetime.now(timezone.utc).isoformat()
        connection.execute(
            """UPDATE applications SET status = ?, status_changed_by = ?, status_changed_at = ?,
               version = version + 1 WHERE id = ?""",
            (status, user_id, changed_at, application_id),
        )
        connection.execute(
            """INSERT INTO application_status_history
               (id, application_id, old_status, new_status, changed_by, changed_at, reason)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), application_id, current["status"], status, user_id, changed_at, reason),
        )
        record_audit(connection, user_id, "STATUS_CHANGED", application_id,
                     {"old_status": current["status"], "new_status": status})
    return "updated"


def application_status_history(connection: sqlite3.Connection, application_id: str) -> list[dict]:
    return [dict(row) for row in connection.execute(
        """SELECT h.old_status, h.new_status, h.changed_by, h.changed_at, h.reason,
                  u.login_name AS changed_by_login
           FROM application_status_history h JOIN users u ON u.id = h.changed_by
           WHERE h.application_id = ? ORDER BY h.rowid DESC""",
        (application_id,),
    )]


def application_ids(connection: sqlite3.Connection, job_id: str | None, status: str | None) -> list[str]:
    clauses = []
    values = []
    if job_id:
        clauses.append("job_id = ?")
        values.append(job_id)
    if status:
        clauses.append("status = ?")
        values.append(status)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    return [row["id"] for row in connection.execute(
        "SELECT id FROM applications" + where + " ORDER BY rowid DESC", values
    )]


def saved_job_ids(connection: sqlite3.Connection, user_id: str) -> list[str]:
    return [row["job_id"] for row in connection.execute(
        "SELECT job_id FROM saved_jobs WHERE user_id = ? ORDER BY created_at DESC, rowid DESC", (user_id,)
    )]


def set_saved_job(connection: sqlite3.Connection, user_id: str, job_id: str, saved: bool) -> bool:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if not connection.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone():
            return False
        if saved:
            connection.execute("INSERT OR IGNORE INTO saved_jobs (user_id, job_id) VALUES (?, ?)", (user_id, job_id))
        else:
            connection.execute("DELETE FROM saved_jobs WHERE user_id = ? AND job_id = ?", (user_id, job_id))
    return True


def filter_skills(connection: sqlite3.Connection, skill_ids: list[str]) -> list[dict] | None:
    results = []
    for skill_id in dict.fromkeys(skill_ids):
        skill = connection.execute(
            "SELECT id, display_name FROM skill_catalog WHERE id = ?", (skill_id,)
        ).fetchone()
        if not skill:
            return None
        aliases = [row["display_alias"] for row in connection.execute(
            "SELECT display_alias FROM skill_aliases WHERE skill_id = ?", (skill_id,)
        )]
        results.append({"name": skill["display_name"], "aliases": aliases,
                        "ambiguous_aliases": ambiguous_aliases(connection, skill_id)})
    return results


def acquire_analysis_lock(connection: sqlite3.Connection, application_id: str, owner_token: str) -> bool:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        now = time.time()
        result = connection.execute(
            """INSERT INTO analysis_locks (application_id, owner_token, expires_at) VALUES (?, ?, ?)
               ON CONFLICT(application_id) DO UPDATE SET owner_token = excluded.owner_token,
                   expires_at = excluded.expires_at WHERE analysis_locks.expires_at <= ?""",
            (application_id, owner_token, now + 90, now),
        )
        return result.rowcount == 1


def release_analysis_lock(connection: sqlite3.Connection, application_id: str, owner_token: str) -> None:
    with connection:
        connection.execute("DELETE FROM analysis_locks WHERE application_id = ? AND owner_token = ?",
                           (application_id, owner_token))


def owns_analysis_lock(connection: sqlite3.Connection, application_id: str, owner_token: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM analysis_locks WHERE application_id = ? AND owner_token = ? AND expires_at > ?",
        (application_id, owner_token, time.time()),
    ).fetchone() is not None


def matching_input(connection: sqlite3.Connection, application_id: str) -> tuple[dict, list[dict], str]:
    row = connection.execute(
        """SELECT a.job_id, j.requirements_revision, c.version AS candidate_version,
                  f.version AS correction_version, r.extracted_text,
                  (SELECT id FROM extraction_results WHERE resume_id = r.id ORDER BY rowid DESC LIMIT 1) AS extraction_id
           FROM applications a JOIN jobs j ON j.id = a.job_id
           JOIN candidates c ON c.id = a.candidate_id
           JOIN field_corrections f ON f.application_id = a.id
           JOIN resumes r ON r.application_id = a.id WHERE a.id = ?""",
        (application_id,),
    ).fetchone()
    if not row:
        raise LookupError("Application not found.")
    skills = []
    for skill in connection.execute(
        """SELECT j.id, j.catalog_skill_id, j.display_name, j.version, c.display_name AS canonical_name
           FROM job_skills j JOIN skill_catalog c ON c.id = j.catalog_skill_id
           WHERE j.job_id = ? ORDER BY j.rowid""",
        (row["job_id"],),
    ):
        entry = dict(skill)
        entry["aliases"] = [alias["display_alias"] for alias in connection.execute(
            "SELECT display_alias FROM skill_aliases WHERE skill_id = ? ORDER BY display_alias",
            (skill["catalog_skill_id"],),
        )]
        if entry["canonical_name"] != entry["display_name"]:
            entry["aliases"].insert(0, entry["canonical_name"])
        entry["ambiguous_aliases"] = ambiguous_aliases(connection, skill["catalog_skill_id"])
        skills.append(entry)
    snapshot = json.dumps({
        "job_revision": row["requirements_revision"], "candidate_version": row["candidate_version"],
        "correction_version": row["correction_version"], "extraction_id": row["extraction_id"],
        "skills": [(skill["id"], skill["version"], skill["aliases"], skill["ambiguous_aliases"]) for skill in skills],
    }, sort_keys=True)
    return dict(row), skills, snapshot


def get_matches(connection: sqlite3.Connection, application_id: str) -> list[dict]:
    rows = connection.execute(
        """SELECT m.job_skill_id, m.skill_name, m.status, m.evidence_quote, m.verification,
                  m.source_line, m.input_snapshot
           FROM match_results m LEFT JOIN job_skills s ON s.id = m.job_skill_id
           WHERE m.application_id = ? ORDER BY s.id IS NULL, s.rowid, m.rowid""",
        (application_id,),
    ).fetchall()
    if not rows:
        return []
    _, _, current_snapshot = matching_input(connection, application_id)
    results = []
    for row in rows:
        item = dict(row)
        item["freshness"] = "Current" if item.pop("input_snapshot") == current_snapshot else "Outdated"
        results.append(item)
    return results


def save_matches(connection: sqlite3.Connection, application_id: str, snapshot: str,
                 job_revision: int, results: list[dict], owner_token: str) -> str:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if not owns_analysis_lock(connection, application_id, owner_token):
            return "expired"
        _, _, current_snapshot = matching_input(connection, application_id)
        outdated = snapshot != current_snapshot
        previous = {row["job_skill_id"]: row["version"] for row in connection.execute(
            "SELECT job_skill_id, version FROM match_results WHERE application_id = ?", (application_id,)
        )}
        connection.execute("DELETE FROM match_results WHERE application_id = ?", (application_id,))
        run_id = str(uuid.uuid4())
        connection.executemany(
            """INSERT INTO match_results
               (application_id, job_skill_id, skill_name, status, raw_ai_label, evidence_quote, verification,
                source_line, job_revision, input_snapshot, matching_run_id, version)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(application_id, result["job_skill_id"], result["skill_name"], result["status"],
              result["raw_ai_label"], result["evidence_quote"], result["verification"], result["source_line"],
              job_revision, snapshot, run_id, previous.get(result["job_skill_id"], 0) + 1)
             for result in results],
        )
        if not owns_analysis_lock(connection, application_id, owner_token):
            connection.rollback()
            return "expired"
    return "outdated" if outdated else "saved"


def summary_snapshot(connection: sqlite3.Connection, application_id: str) -> str:
    _, _, inputs = matching_input(connection, application_id)
    matches = [dict(row) for row in connection.execute(
        """SELECT job_skill_id, matching_run_id, version FROM match_results
           WHERE application_id = ? ORDER BY job_skill_id""", (application_id,),
    )]
    return json.dumps({"inputs": inputs, "matches": matches}, sort_keys=True)


def get_summary(connection: sqlite3.Connection, application_id: str) -> dict | None:
    row = connection.execute(
        "SELECT summary_text, evidence_json, input_snapshot, format FROM summaries WHERE application_id = ?",
        (application_id,),
    ).fetchone()
    if not row:
        return None
    return {
        "summary_text": row["summary_text"],
        "evidence": json.loads(row["evidence_json"]),
        "format": row["format"],
        "freshness": "Current" if row["format"] == "deterministic"
        and row["input_snapshot"] == summary_snapshot(connection, application_id) else "Outdated",
    }


def save_summary(connection: sqlite3.Connection, application_id: str, snapshot: str,
                 job_revision: int, summary_text: str, evidence: list[dict], owner_token: str) -> str:
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if not owns_analysis_lock(connection, application_id, owner_token):
            return "expired"
        outdated = snapshot != summary_snapshot(connection, application_id)
        connection.execute(
            """INSERT INTO summaries (application_id, summary_text, evidence_json, job_revision, input_snapshot, format)
               VALUES (?, ?, ?, ?, ?, 'deterministic')
               ON CONFLICT(application_id) DO UPDATE SET summary_text = excluded.summary_text,
                   evidence_json = excluded.evidence_json, job_revision = excluded.job_revision,
                   input_snapshot = excluded.input_snapshot, format = excluded.format""",
            (application_id, summary_text, json.dumps(evidence), job_revision, snapshot),
        )
        if not owns_analysis_lock(connection, application_id, owner_token):
            connection.rollback()
            return "expired"
    return "outdated" if outdated else "saved"
