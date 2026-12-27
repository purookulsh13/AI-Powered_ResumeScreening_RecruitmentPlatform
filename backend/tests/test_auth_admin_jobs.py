import sqlite3
import logging
import time
import json
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.api import admin as admin_api, auth as auth_api
from app.db import authenticate_login, connect, initialize, record_audit
from app.core.security import password_hash
from app.main import configure_privacy_logging, create_app
from app.models import SCHEMA
from app.seed_admin import seed_admin


def test_hr_access_migration_preserves_legacy_data_and_login(tmp_path):
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as db:
        db.executescript(SCHEMA)
        db.executescript("DROP TABLE access_requests; DROP TABLE access_request_attempts;")
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role) VALUES (?, ?, ?, 'hr')",
            ("legacy-hr", "legacy-login", password_hash.hash("synthetic-legacy-password")),
        )
        db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES ('job', 'Synthetic job', 0, 1)")
        db.execute("INSERT INTO candidates (id) VALUES ('candidate')")
        db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES ('application', 'candidate', 'job', 'legacy-hr')")
        record_audit(db, "legacy-hr", "JOB_CREATED", "job", {"fields": ["title", "requirements"]})

    initialize(database)
    initialize(database)
    with connect(database) as db:
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        assert {"work_email", "employee_id", "phone", "office_location"} <= columns
        assert db.execute("SELECT COUNT(*) FROM access_requests").fetchone()[0] == 0
        assert db.execute("SELECT title FROM jobs WHERE id = 'job'").fetchone()[0] == "Synthetic job"
        assert db.execute("SELECT uploaded_by FROM applications WHERE id = 'application'").fetchone()[0] == "legacy-hr"
        assert db.execute("SELECT COUNT(*) FROM audit_events WHERE action = 'JOB_CREATED'").fetchone()[0] == 1
        status, user = authenticate_login(db, "legacy-login", "synthetic-legacy-password")
        assert status == "ok" and user["id"] == "legacy-hr"


@pytest.fixture
def client(tmp_path):
    database = tmp_path / "test.db"
    seed_admin(database, "admin", "synthetic-admin-password")
    with TestClient(create_app(database)) as client:
        yield client, database


def login(client, name, password):
    response = client.post("/api/auth/login", json={"login_name": name, "password": password})
    assert response.status_code == 200
    return {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}


def seed_legacy_hr(client, login_name="hr", password="synthetic-hr-password", real_name="Synthetic HR"):
    user_id = str(uuid.uuid4())
    with sqlite3.connect(client.app.state.database) as db:
        admin_id = db.execute("SELECT id FROM users WHERE role = 'admin'").fetchone()[0]
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role, created_by, real_name) VALUES (?, ?, ?, 'hr', ?, ?)",
            (user_id, login_name, password_hash.hash(password), admin_id, real_name),
        )
        record_audit(db, admin_id, "HR_CREATED", user_id, {"is_active": True})
    return user_id


def create_hr(client):
    headers = login(client, "admin", "synthetic-admin-password")
    return seed_legacy_hr(client), headers


def job_skills(client, *names):
    catalog = client.get("/api/skills").json()
    return [
        {"catalog_skill_id": next(skill["id"] for skill in catalog if skill["display_name"] == name),
         "requirement_type": "must_have", "weight": 1}
        for name in names
    ]


def test_admin_hr_roles_and_deactivation(client):
    browser, _ = client
    hr_id, admin_headers = create_hr(browser)
    assert browser.get("/api/jobs").status_code == 403
    assert browser.patch(f"/api/admin/hr-users/{hr_id}", json={"is_active": False}).status_code == 403

    with TestClient(browser.app) as hr:
        hr_headers = login(hr, "hr", "synthetic-hr-password")
        assert hr.get("/api/admin/hr-users").status_code == 403
        assert hr.get("/api/jobs").status_code == 200
        assert browser.patch(
            f"/api/admin/hr-users/{hr_id}", headers=admin_headers, json={"is_active": False}
        ).status_code == 200
        assert hr.get("/api/jobs").status_code == 401
        assert hr.post("/api/auth/logout", headers=hr_headers).status_code == 401
        assert browser.patch(
            f"/api/admin/hr-users/{hr_id}", headers=admin_headers, json={"is_active": True}
        ).status_code == 200
        login(hr, "hr", "synthetic-hr-password")
        assert hr.get("/api/jobs").status_code == 200


def test_admin_names_overview_audit_pagination_and_stable_references(client):
    browser, database = client
    hr_id, headers = create_hr(browser)
    assert browser.post("/api/admin/hr-users", headers=headers, json={}).status_code == 405
    assert browser.patch(f"/api/admin/hr-users/{hr_id}", headers=headers,
                         json={"real_name": "  Updated HR  "}).status_code == 200
    assert browser.patch(f"/api/admin/hr-users/{hr_id}", headers=headers,
                         json={"real_name": "  "}).status_code == 422
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES ('j1', 'AI Engineer', 0, 1)")
        db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES ('j2', 'Other Job', 0, 1)")
        db.execute("INSERT INTO candidates (id, email_display) VALUES ('c1', 'private@example.test')")
        db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES ('a1', 'c1', 'j1', ?)", (hr_id,))
        db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES ('a2', 'c1', 'j2', ?)", (hr_id,))
        record_audit(db, hr_id, "RESUME_UPLOADED", "a1")
        record_audit(db, hr_id, "STATUS_CHANGED", "a1", {"old_status": "New", "new_status": "Shortlisted"})
        refs = db.execute("SELECT application_id, number FROM application_references ORDER BY number").fetchall()
    overview = browser.get("/api/admin/overview").json()
    assert next(row for row in overview["hr_candidates"] if row["id"] == hr_id)["candidate_count"] == 1
    assert all(event["action"] != "STATUS_CHANGED" for event in overview["recent_activity"])
    assert next(e for e in overview["recent_activity"] if e["action"] == "RESUME_UPLOADED")["person"] == "Updated HR"
    audit = browser.get("/api/admin/audit", params={"action": "STATUS_CHANGED"}).json()
    assert audit[0]["change_label"] == "Changed status: New → Shortlisted"
    assert audit[0]["item"] == f"Application #{refs[0][1]} – AI Engineer"
    assert "private@example.test" not in str(audit)
    assert len(browser.get("/api/admin/audit", params={"limit": 1, "offset": 1}).json()) == 1
    assert browser.get("/api/admin/audit", params={"limit": 102}).status_code == 422
    assert browser.get("/api/admin/hr-users").json()[0]["real_name"] == "Updated HR"
    initialize(database)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT application_id, number FROM application_references ORDER BY number").fetchall() == refs
        assert "Updated HR" not in str(db.execute(
            "SELECT changes_json FROM audit_events WHERE action = 'HR_NAME_UPDATED'").fetchall())


def test_admin_cannot_access_candidate_workflows(client):
    browser, _ = client
    _, headers = create_hr(browser)
    assert browser.get("/api/applications/example").status_code == 403
    assert browser.get("/api/applications/example/resume").status_code == 403
    assert browser.patch("/api/applications/example/status", headers=headers,
                         json={"status": "In Review", "version": 1}).status_code == 403
    assert browser.post("/api/applications/example/matching", headers=headers).status_code == 403
    assert browser.post("/api/applications/example/summary", headers=headers).status_code == 403
    assert browser.post("/api/jobs/example/applications", headers=headers,
                        files={"file": ("sample.pdf", b"sample", "application/pdf")}).status_code == 403


def test_dashboard_requires_hr_and_scopes_recent_applications(client):
    browser, database = client
    _, admin_headers = create_hr(browser)
    assert browser.get("/api/dashboard").status_code == 403
    seed_legacy_hr(browser, "other-hr", real_name="Other HR")
    with TestClient(browser.app) as first, TestClient(browser.app) as second, TestClient(browser.app) as anonymous:
        assert anonymous.get("/api/dashboard").status_code == 401
        login(first, "hr", "synthetic-hr-password")
        login(second, "other-hr", "synthetic-hr-password")
        first_id = first.get("/api/auth/me").json()["id"]
        second_id = second.get("/api/auth/me").json()["id"]
        with sqlite3.connect(database) as db:
            for number, uploader in enumerate((first_id, second_id, None)):
                suffix = str(number)
                db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years, created_by) "
                           "VALUES (?, ?, 0, 1, ?)", ("j" + suffix, "Job " + suffix, uploader))
                db.execute("INSERT INTO candidates (id) VALUES (?)", ("c" + suffix,))
                db.execute("INSERT INTO applications (id, candidate_id, job_id, status, uploaded_by) "
                           "VALUES (?, ?, ?, 'In Review', ?)", ("a" + suffix, "c" + suffix, "j" + suffix, uploader))
                db.execute("INSERT INTO resumes (id, application_id, private_file_path, byte_size, content_type, "
                           "processing_state, extracted_text) VALUES (?, ?, 'private', 1, 'application/pdf', 'COMPLETED', '')",
                           ("r" + suffix, "a" + suffix))
                db.execute("INSERT INTO extraction_results (id, resume_id, data_json, processing_state) "
                           "VALUES (?, ?, ?, 'COMPLETED')", ("e" + suffix, "r" + suffix, '{"name":"Original"}'))
                db.execute("INSERT INTO field_corrections (application_id, corrected_values) VALUES (?, ?)",
                           ("a" + suffix, '{"name":"Corrected"}'))
        result = first.get("/api/dashboard")
        assert result.status_code == 200
        assert result.json()["jobs"] == 1
        assert result.json()["applications_by_status"]["In Review"] == 1
        assert result.json()["recent_applications"] == [{
            "id": "a0", "name": "Corrected", "job_title": "Job 0", "status": "In Review",
        }]
        assert second.get("/api/dashboard").json()["recent_applications"][0]["id"] == "a1"
        assert "a1" not in result.text and "a2" not in result.text


def test_dashboard_limits_recent_uploads(client):
    browser, database = client
    create_hr(browser)
    with TestClient(browser.app) as hr:
        login(hr, "hr", "synthetic-hr-password")
        user_id = hr.get("/api/auth/me").json()["id"]
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years, created_by) "
                       "VALUES ('job', 'Job', 0, 1, ?)", (user_id,))
            for number in range(6):
                db.execute("INSERT INTO candidates (id) VALUES (?)", (f"c{number}",))
                db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES (?, ?, 'job', ?)",
                           (f"a{number}", f"c{number}", user_id))
        dashboard = hr.get("/api/dashboard").json()
        assert dashboard["applications_by_status"]["New"] == 6
        assert [row["id"] for row in dashboard["recent_applications"]] == ["a5", "a4", "a3", "a2", "a1"]


def test_admin_job_archive_is_authorized_and_hides_skills(client):
    browser, _ = client
    _, admin_headers = create_hr(browser)
    with TestClient(browser.app) as hr:
        hr_headers = login(hr, "hr", "synthetic-hr-password")
        job = hr.post("/api/jobs", headers=hr_headers, json={
            "title": "Engineer", "skills": job_skills(hr, "Python"),
            "min_experience_years": 0, "max_experience_years": 4,
        }).json()
        assert hr.get("/api/admin/jobs").status_code == 403
        assert hr.patch(f"/api/admin/jobs/{job['id']}/archive", headers=hr_headers,
                        json={"is_archived": True, "expected_version": 1}).status_code == 403
        listed = browser.get("/api/admin/jobs")
        assert listed.status_code == 200
        row = listed.json()[0]
        assert set(row) == {"id", "title", "created_by", "creator_login", "is_archived", "version",
                            "application_count", "hired_count", "vacancies"}
        assert row["creator_login"] == "hr"
        assert row["application_count"] == 0
        assert row["hired_count"] == 0 and row["vacancies"] is None
        assert "Python" not in listed.text
        url = f"/api/admin/jobs/{job['id']}/archive"
        archived = browser.patch(url, headers=admin_headers, json={"is_archived": True, "expected_version": 1})
        assert archived.status_code == 200
        assert archived.json()["is_archived"] is True
        assert browser.patch(url, headers=admin_headers, json={"is_archived": False, "expected_version": 1}).status_code == 409
        assert browser.patch(url, headers=admin_headers, json={"is_archived": False, "expected_version": 2}).json()["is_archived"] is False
        assert browser.post("/api/jobs", headers=admin_headers, json={}).status_code == 403
        assert browser.get("/api/applications").status_code == 403


def test_admin_job_migration_preserves_legacy_data_and_is_idempotent(tmp_path):
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as db:
        db.executescript("""
            CREATE TABLE users (
                id TEXT PRIMARY KEY, login_name TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
                role TEXT NOT NULL, is_active INTEGER NOT NULL DEFAULT 1,
                created_by TEXT REFERENCES users(id), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO users (id, login_name, password_hash, role)
                VALUES ('legacy-hr', 'legacy', 'synthetic-hash', 'hr');
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, min_experience_years REAL NOT NULL,
                max_experience_years REAL NOT NULL, requirements_revision INTEGER NOT NULL DEFAULT 1,
                version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE candidates (
                id TEXT PRIMARY KEY, email_display TEXT, email_normalized TEXT UNIQUE,
                version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE applications (
                id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL REFERENCES candidates(id),
                job_id TEXT NOT NULL REFERENCES jobs(id), status TEXT NOT NULL DEFAULT 'New',
                status_changed_by TEXT REFERENCES users(id), status_changed_at TEXT,
                version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, job_id)
            );
            INSERT INTO jobs (id, title, min_experience_years, max_experience_years, version)
                VALUES ('job', 'Legacy job', 0, 3, 4);
            INSERT INTO candidates (id) VALUES ('candidate');
            INSERT INTO applications (id, candidate_id, job_id, status)
                VALUES ('application', 'candidate', 'job', 'In Review');
        """)
    initialize(database)
    initialize(database)
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT title, version, created_by, is_archived, vacancies FROM jobs").fetchone() == (
            "Legacy job", 4, None, 0, None,
        )
        assert db.execute("SELECT status, uploaded_by FROM applications").fetchone() == ("In Review", None)
        assert db.execute("SELECT login_name, real_name FROM users").fetchone() == ("legacy", None)
        assert db.execute("SELECT application_id, number FROM application_references").fetchall() == [("application", 1)]
        assert db.execute("SELECT COUNT(*) FROM application_reviews").fetchone()[0] == 0
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE jobs SET vacancies = 0 WHERE id = 'job'")


def test_job_vacancies_are_validated_versioned_and_optional(client):
    browser, _ = client
    hr_id, admin_headers = create_hr(browser)
    with TestClient(browser.app) as hr:
        headers = login(hr, "hr", "synthetic-hr-password")
        payload = {"title": "Engineer", "skills": job_skills(hr, "Python"),
                   "min_experience_years": 0, "max_experience_years": 4}
        for invalid in (0, -1, 1.5, True, "2", 9223372036854775808):
            assert hr.post("/api/jobs", headers=headers, json={**payload, "vacancies": invalid}).status_code == 422
        job = hr.post("/api/jobs", headers=headers, json={**payload, "vacancies": 3}).json()
        assert job["vacancies"] == 3 and job["requirements_revision"] == 1
        url = f"/api/jobs/{job['id']}"
        updated = hr.patch(url, headers=headers, json={**payload, "vacancies": 4, "expected_version": 1})
        assert updated.status_code == 200
        assert updated.json()["vacancies"] == 4 and updated.json()["requirements_revision"] == 1
        assert hr.patch(url, headers=headers, json={**payload, "vacancies": 5, "expected_version": 1}).status_code == 409
        legacy = hr.patch(url, headers=headers, json={**payload, "expected_version": 2})
        assert legacy.json()["vacancies"] == 4
        cleared = hr.patch(url, headers=headers, json={**payload, "vacancies": None, "expected_version": 3})
        assert cleared.json()["vacancies"] is None
        assert browser.get(f"{url}/review-order").status_code == 403
        assert hr.get("/api/jobs/unknown/review-order").status_code == 404
        with TestClient(browser.app) as anonymous:
            assert anonymous.get(f"{url}/review-order").status_code == 401
        assert browser.patch(f"/api/admin/hr-users/{hr_id}", headers=admin_headers,
                             json={"is_active": False}).status_code == 200
        assert hr.get(f"{url}/review-order").status_code == 401


def test_admin_audit_is_filtered_append_only_and_contains_no_free_text(client):
    browser, database = client
    _, admin_headers = create_hr(browser)
    with TestClient(browser.app) as hr:
        hr_headers = login(hr, "hr", "synthetic-hr-password")
        hr_id = hr.get("/api/auth/me").json()["id"]
        private_text = "synthetic-person@example.test"
        assert hr.post("/api/jobs", headers=hr_headers, json={
            "title": "Synthetic Engineer", "skills": job_skills(hr, "Python"),
            "min_experience_years": 0, "max_experience_years": 4,
        }).status_code == 201
        assert hr.get("/api/admin/audit").status_code == 403
        assert browser.post("/api/auth/login", json={"login_name": private_text, "password": "wrong"}).status_code == 401
        login(browser, "admin", "synthetic-admin-password")
        today = datetime.now(timezone.utc).date().isoformat()
        response = browser.get("/api/admin/audit", params={"actor_id": hr_id, "action": "JOB_CREATED",
                                                           "date_from": today, "date_to": today})
        assert response.status_code == 200
        assert [event["action"] for event in response.json()] == ["JOB_CREATED"]
        all_events = browser.get("/api/admin/audit").json()
        assert {"LOGIN_SUCCESS", "LOGIN_FAILED", "HR_CREATED", "JOB_CREATED"} <= {
            event["action"] for event in all_events
        }
        assert private_text not in str(all_events)
        assert "Python" not in str(all_events)
        assert browser.post("/api/auth/login", json={"login_name": "hr", "password": "wrong"}).status_code == 401
        filtered_failures = browser.get("/api/admin/audit", params={"actor_id": hr_id, "action": "LOGIN_FAILED"})
        assert len(filtered_failures.json()) == 1
        assert filtered_failures.json()[0]["actor_user_id"] is None
        assert filtered_failures.json()[0]["target_id"] == hr_id
        assert browser.get("/api/admin/audit", params={"date_from": "2026-12-31", "date_to": "2026-01-01"}).status_code == 422
    with sqlite3.connect(database) as db:
        assert private_text not in str(db.execute("SELECT * FROM audit_events").fetchall())
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM audit_events")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE audit_events SET action = 'LOGIN_SUCCESS'")


def test_audit_failure_rolls_back_job_creation(client):
    browser, database = client
    create_hr(browser)
    headers = login(browser, "hr", "synthetic-hr-password")
    skills = job_skills(browser, "Python")
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TRIGGER reject_audit BEFORE INSERT ON audit_events
                      BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END""")
    response = browser.post("/api/jobs", headers=headers, json={
        "title": "Engineer", "skills": skills, "min_experience_years": 0, "max_experience_years": 1,
    })
    assert response.status_code == 500
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0


def test_admin_overview_returns_only_safe_counts_and_recent_events(client):
    browser, database = client
    _, admin_headers = create_hr(browser)
    with TestClient(browser.app) as hr:
        headers = login(hr, "hr", "synthetic-hr-password")
        job = hr.post("/api/jobs", headers=headers, json={
            "title": "Engineer", "skills": job_skills(hr, "Python"),
            "min_experience_years": 0, "max_experience_years": 2,
        }).json()
        assert hr.get("/api/admin/overview").status_code == 403
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO candidates (id, email_display) VALUES ('candidate', 'private@example.test')")
            db.execute("INSERT INTO applications (id, candidate_id, job_id) VALUES ('app', 'candidate', ?)", (job["id"],))
        overview = browser.get("/api/admin/overview")
        assert overview.status_code == 200
        assert overview.json()["counts"] == {"active_hr": 1, "inactive_hr": 0, "jobs": 1, "applications": 1}
        assert len(overview.json()["recent_activity"]) <= 5
        assert "private@example.test" not in overview.text
        assert "Python" not in overview.text
        assert '"candidate"' not in overview.text


def test_reports_are_aggregate_and_hr_analytics_are_personal(client):
    browser, database = client
    _, admin_headers = create_hr(browser)
    seed_legacy_hr(browser, "hr-two", real_name="Second HR")
    with TestClient(browser.app) as first, TestClient(browser.app) as second:
        first_headers = login(first, "hr", "synthetic-hr-password")
        second_headers = login(second, "hr-two", "synthetic-hr-password")
        first_id = first.get("/api/auth/me").json()["id"]
        second_id = second.get("/api/auth/me").json()["id"]
        payload = {"title": "Engineer", "skills": job_skills(first, "Python"),
                   "min_experience_years": 0, "max_experience_years": 1}
        first_job = first.post("/api/jobs", headers=first_headers, json=payload).json()["id"]
        second_job = second.post("/api/jobs", headers=second_headers, json=payload).json()["id"]
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES ('old', 'Old', 0, 1)")
            for candidate, application, job_id, uploader in (
                ("c1", "a1", first_job, first_id), ("c2", "a2", second_job, second_id),
                ("c3", "a3", first_job, None),
            ):
                db.execute("INSERT INTO candidates (id, email_display) VALUES (?, ?)", (candidate, "private@example.test"))
                db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES (?, ?, ?, ?)",
                           (application, candidate, job_id, uploader))
        analytics = first.get("/api/me/recruitment-analytics")
        assert analytics.status_code == 200
        assert analytics.json()["jobs"] == 1
        assert analytics.json()["applications"] == 1
        assert analytics.json()["applications_by_job"] == [{"job_id": first_job, "count": 1}]
        assert analytics.json()["recent_application_ids"] == ["a1"]
        assert second_id not in analytics.text
        assert first.get("/api/admin/reports").status_code == 403
        assert browser.get("/api/me/recruitment-analytics").status_code == 403
        reports = browser.get("/api/admin/reports")
        assert reports.status_code == 200
        assert sum(row["count"] for row in reports.json()["jobs_per_day"]) == 3
        assert sum(row["count"] for row in reports.json()["applications_per_day"]) == 3
        assert reports.json()["unknown_attribution"] == {"jobs": 1, "applications": 1}
        assert len(reports.json()["hr_activity"]) == 2
        assert "private@example.test" not in reports.text
        assert "candidate" not in reports.text


def test_personal_review_activity_is_idempotent_scoped_and_authorized(client):
    browser, database = client
    first_id, admin_headers = create_hr(browser)
    seed_legacy_hr(browser, "hr-two", real_name="Second HR")
    with TestClient(browser.app) as first, TestClient(browser.app) as second, TestClient(browser.app) as parallel:
        first_headers = login(first, "hr", "synthetic-hr-password")
        second_headers = login(second, "hr-two", "synthetic-hr-password")
        parallel_headers = login(parallel, "hr", "synthetic-hr-password")
        second_id = second.get("/api/auth/me").json()["id"]
        payload = {"title": "Synthetic job", "skills": job_skills(first, "Python"),
                   "min_experience_years": 0, "max_experience_years": 1}
        job_id = first.post("/api/jobs", headers=first_headers, json=payload).json()["id"]
        with sqlite3.connect(database) as db:
            for number, uploader in enumerate((first_id, first_id, second_id, None), 1):
                db.execute("INSERT INTO candidates (id) VALUES (?)", (f"c{number}",))
                db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES (?, ?, ?, ?)",
                           (f"a{number}", f"c{number}", job_id, uploader))
                db.execute(
                    """INSERT INTO resumes (id, application_id, private_file_path, byte_size, content_type,
                       processing_state, extracted_text) VALUES (?, ?, 'private', 1, 'application/pdf', 'COMPLETED', '')""",
                    (f"r{number}", f"a{number}"),
                )
                db.execute("INSERT INTO field_corrections (application_id) VALUES (?)", (f"a{number}",))
            db.execute("UPDATE applications SET status = 'Hired' WHERE id = 'a2'")
            for event_id, app_id, actor, old, new in (
                ("h1", "a1", first_id, "New", "In Review"),
                ("h2", "a3", first_id, "In Review", "Shortlisted"),
                ("h3", "a2", second_id, "New", "In Review"),
            ):
                db.execute(
                    """INSERT INTO application_status_history
                       (id, application_id, old_status, new_status, changed_by, changed_at, reason)
                       VALUES (?, ?, ?, ?, ?, '2026-01-01T10:00:00+00:00', 'private synthetic reason')""",
                    (event_id, app_id, old, new, actor),
                )
        before = first.get("/api/me/recruitment-analytics").json()
        assert (before["jobs"], before["applications"], before["reviews"], before["pending_reviews"],
                before["status_changes"]) == (1, 2, 0, 2, 2)
        assert first.get("/api/applications/a1").status_code == 200
        assert first.get("/api/applications").status_code == 200
        assert first.get("/api/me/recruitment-analytics").json()["reviews"] == 0
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO candidates (id) VALUES ('missing-profile-candidate')")
            db.execute("INSERT INTO applications (id, candidate_id, job_id) VALUES ('missing-profile', 'missing-profile-candidate', ?)",
                       (job_id,))
        assert first.post("/api/applications/missing/review", headers=first_headers, json={}).status_code == 404
        assert first.post("/api/applications/missing-profile/review", headers=first_headers, json={}).status_code == 404
        assert first.post("/api/applications/a1/review", headers=first_headers,
                          json={"hr_user_id": second_id}).status_code == 422
        assert browser.post("/api/applications/a1/review", headers=admin_headers, json={}).status_code == 403
        with TestClient(browser.app) as anonymous:
            assert anonymous.post("/api/applications/a1/review", json={}).status_code == 401
            assert anonymous.get("/api/me/recruitment-analytics").status_code == 401
        assert first.post("/api/applications/a1/review", headers=first_headers, json={}).status_code == 204
        with sqlite3.connect(database) as db:
            original_time = db.execute(
                "SELECT first_reviewed_at FROM application_reviews WHERE application_id = 'a1' AND hr_user_id = ?",
                (first_id,),
            ).fetchone()[0]
        assert first.post("/api/applications/a1/review", headers=first_headers, json={}).status_code == 204
        assert first.post("/api/applications/a3/review", headers=first_headers, json={}).status_code == 204
        assert second.post("/api/applications/a1/review", headers=second_headers, json={}).status_code == 204
        own = first.get("/api/me/recruitment-analytics").json()
        other = second.get("/api/me/recruitment-analytics").json()
        assert (own["reviews"], own["pending_reviews"], own["status_changes"]) == (2, 1, 2)
        assert (other["reviews"], other["pending_reviews"], other["status_changes"]) == (1, 1, 1)
        assert {event["kind"] for event in own["recent_activity"]} == {
            "job_created", "resume_uploaded", "status_changed", "reviewed",
        }
        assert all(event["target_id"] != "a4" for event in own["recent_activity"])
        assert not any(event["kind"] == "status_changed" and event["target_id"] == "a2"
                       for event in own["recent_activity"])
        assert "private synthetic reason" not in str(own)
        assert len(own["recent_activity"]) <= 10
        assert [event["occurred_at"] for event in own["recent_activity"]] == sorted(
            [event["occurred_at"] for event in own["recent_activity"]], reverse=True,
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = [
                pool.submit(first.post, "/api/applications/a2/review", headers=first_headers, json={}),
                pool.submit(parallel.post, "/api/applications/a2/review", headers=parallel_headers, json={}),
            ]
            assert all(response.result(timeout=10).status_code == 204 for response in responses)
        with sqlite3.connect(database) as db:
            assert db.execute("SELECT COUNT(*) FROM application_reviews WHERE application_id = 'a2' AND hr_user_id = ?",
                              (first_id,)).fetchone()[0] == 1
            assert db.execute("SELECT first_reviewed_at FROM application_reviews WHERE application_id = 'a1' AND hr_user_id = ?",
                              (first_id,)).fetchone()[0] == original_time
            assert db.execute("SELECT status FROM applications WHERE id = 'a2'").fetchone()[0] == "Hired"
        assert first.get("/api/me/recruitment-analytics").json()["pending_reviews"] == 0
        assert browser.patch(f"/api/admin/hr-users/{first_id}", headers=admin_headers,
                             json={"is_active": False}).status_code == 200
        assert first.post("/api/applications/a1/review", headers=first_headers, json={}).status_code == 401
        assert first.get("/api/me/recruitment-analytics").status_code == 401


def test_admin_reports_preserve_contributors_without_hired_list(client, caplog):
    browser, database = client
    first_id, admin_headers = create_hr(browser)
    admin_id = browser.get("/api/auth/me").json()["id"]
    second_id = seed_legacy_hr(browser, "hr-two", real_name="Second HR")
    with TestClient(browser.app) as first, TestClient(browser.app) as second, TestClient(browser.app) as anonymous:
        first_headers = login(first, "hr", "synthetic-hr-password")
        second_headers = login(second, "hr-two", "synthetic-hr-password")
        payload = {"title": "Synthetic job", "skills": job_skills(first, "Python"),
                   "min_experience_years": 0, "max_experience_years": 1}
        first_job = first.post("/api/jobs", headers=first_headers, json={**payload, "vacancies": 3}).json()["id"]
        second_job = second.post("/api/jobs", headers=second_headers, json=payload).json()["id"]
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) "
                       "VALUES ('legacy-job', 'Legacy job', 0, 1)")
            for number, job_id, status, uploader in (
                (1, first_job, "Hired", first_id), (2, first_job, "Hired", None),
                (3, first_job, "In Review", second_id), (4, second_job, "Hired", first_id),
                (5, second_job, "Hired", second_id),
            ):
                email = None if number == 2 else f"synthetic{number}@example.test"
                db.execute("INSERT INTO candidates (id, email_display) VALUES (?, ?)", (f"c{number}", email))
                db.execute("INSERT INTO applications (id, candidate_id, job_id, status, uploaded_by) "
                           "VALUES (?, ?, ?, ?, ?)", (f"a{number}", f"c{number}", job_id, status, uploader))
                db.execute(
                    """INSERT INTO resumes (id, application_id, private_file_path, byte_size, content_type,
                       processing_state, extracted_text) VALUES (?, ?, 'private', 1, 'application/pdf', 'COMPLETED', ?)""",
                    (f"r{number}", f"a{number}", "Synthetic resume private text"),
                )
                original = {"name": None if number == 2 else f"Synthetic {number}",
                            "phone": "private synthetic phone", "skills": ["PrivateSyntheticSkill"]}
                db.execute("INSERT INTO extraction_results (id, resume_id, data_json, processing_state) "
                           "VALUES (?, ?, ?, 'COMPLETED')", (f"e{number}", f"r{number}", json.dumps(original)))
                corrected = {"name": "Corrected Synthetic One", "email": "not-identity@example.test",
                             "phone": "private corrected phone"} if number == 1 else {}
                db.execute("INSERT INTO field_corrections (application_id, corrected_values) VALUES (?, ?)",
                           (f"a{number}", json.dumps(corrected)))
            for event_id, app_id, actor, old, new, when in (
                ("h1", "a1", first_id, "New", "Hired", "2026-01-01T10:00:00+00:00"),
                ("h2", "a1", second_id, "In Review", "Hired", "2026-02-01T10:00:00+00:00"),
                ("h3", "a3", second_id, "New", "Hired", "2026-01-01T10:00:00+00:00"),
                ("h4", "a3", second_id, "Hired", "In Review", "2026-02-01T10:00:00+00:00"),
                ("h5", "a4", first_id, "New", "Hired", "2026-03-01T10:00:00+00:00"),
                ("h6", "a5", admin_id, "New", "Hired", "2026-04-01T10:00:00+00:00"),
            ):
                db.execute("INSERT INTO application_status_history "
                           "(id, application_id, old_status, new_status, changed_by, changed_at, reason) "
                           "VALUES (?, ?, ?, ?, ?, ?, 'private synthetic reason')",
                           (event_id, app_id, old, new, actor, when))
            for app_id, user_id in (("a1", first_id), ("a3", first_id), ("a1", second_id)):
                db.execute("INSERT INTO application_reviews VALUES (?, ?, '2026-01-01T10:00:00+00:00')",
                           (app_id, user_id))

        assert first.get("/api/admin/reports/hired").status_code == 404
        assert first.get("/api/admin/reports").status_code == 403
        assert first.get("/api/admin/jobs").status_code == 403
        assert anonymous.get("/api/admin/reports/hired").status_code == 404
        report = browser.get("/api/admin/reports").json()
        by_hr = {item["user_id"]: item for item in report["hr_recruitment"]}
        assert by_hr[first_id] == {"user_id": first_id, "login_name": "hr", "jobs_created": 1,
                                   "uploads": 2, "reviews": 2, "current_hires": 1}
        assert by_hr[second_id] == {"user_id": second_id, "login_name": "hr-two", "jobs_created": 1,
                                    "uploads": 2, "reviews": 1, "current_hires": 1}
        assert report["unknown_hire_attribution"] == 1
        assert report["unknown_attribution"] == {"jobs": 1, "applications": 1}
        jobs = {item["id"]: item for item in browser.get("/api/admin/jobs").json()}
        assert (jobs[first_job]["application_count"], jobs[first_job]["hired_count"],
                jobs[first_job]["vacancies"]) == (3, 2, 3)
        assert (jobs[second_job]["hired_count"], jobs[second_job]["vacancies"]) == (2, None)

        response = browser.get("/api/admin/reports/hired")
        assert response.status_code == 404
        for secret in ("private synthetic phone", "private corrected phone", "PrivateSyntheticSkill",
                       "Synthetic resume private text", "not-identity@example.test", "private synthetic reason",
                       "Corrected Synthetic One", "synthetic1@example.test"):
            assert secret not in response.text and secret not in str(report) and secret not in caplog.text
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO audit_events (id, actor_user_id, action, target_type, changes_json, created_at) "
                       "VALUES ('old-hired-view', ?, 'HIRED_LIST_VIEWED', 'report', '{}', '2026-01-01')", (admin_id,))
        audit = browser.get("/api/admin/audit", params={"action": "HIRED_LIST_VIEWED"}).json()
        assert len(audit) == 1 and audit[0]["item"] == "Hired list"
        assert "Corrected Synthetic One" not in str(audit) and "synthetic1@example.test" not in str(audit)
        promotion = browser.patch(f"/api/admin/users/{second_id}/role", headers=admin_headers,
                                  json={"role": "admin", "password": "synthetic-admin-password", "confirmed": True})
        assert promotion.status_code == 200
        after = browser.get("/api/admin/reports").json()
        assert next(item for item in after["hr_recruitment"] if item["user_id"] == second_id) == by_hr[second_id]
        assert after["unknown_hire_attribution"] == 1


def test_removed_settings_and_notifications_preserve_history_and_login_security(client):
    browser, database = client
    hr_id, admin_headers = create_hr(browser)
    with sqlite3.connect(database) as db:
        db.execute("UPDATE platform_settings SET default_theme = 'dark'")
        admin_id = db.execute("SELECT id FROM users WHERE role = 'admin'").fetchone()[0]
        event_id = db.execute("SELECT id FROM audit_events WHERE action = 'HR_CREATED'").fetchone()[0]
        db.execute("INSERT INTO notifications (id, recipient_user_id, event_id, kind, created_at) "
                   "VALUES ('old', ?, ?, 'ACCOUNT_CHANGED', '2026-01-01')", (admin_id, event_id))
    assert browser.get("/api/admin/settings").status_code == 404
    assert browser.patch("/api/admin/settings", headers=admin_headers, json={}).status_code in (404, 405)
    assert browser.get("/api/admin/notifications").status_code == 404
    assert browser.patch("/api/admin/notifications/old", headers=admin_headers, json={}).status_code in (404, 405)
    assert browser.patch(f"/api/admin/hr-users/{hr_id}", headers=admin_headers,
                         json={"is_active": False}).status_code == 200
    for _ in range(5):
        assert browser.post("/api/auth/login", json={"login_name": "missing", "password": "wrong"}).status_code == 401
    assert browser.post("/api/auth/login", json={"login_name": "missing", "password": "wrong"}).status_code == 429
    assert browser.get("/api/auth/me").json()["default_theme"] == "system"
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM notifications").fetchone()[0] == 1
        assert db.execute("SELECT default_theme FROM platform_settings").fetchone()[0] == "dark"


def test_login_and_csrf_errors(client):
    browser, _ = client
    assert browser.get("/api/jobs").status_code == 401
    assert browser.post(
        "/api/auth/login", json={"login_name": "admin", "password": "wrong"}
    ).status_code == 401
    headers = login(browser, "admin", "synthetic-admin-password")
    assert browser.patch("/api/admin/hr-users/unused", json={"is_active": False}).status_code == 403
    assert browser.post("/api/auth/logout", headers=headers).status_code == 200
    assert browser.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("name", ["admin", "unknown"])
def test_login_backoff_and_expiry(client, name):
    browser, database = client
    for _ in range(5):
        assert browser.post("/api/auth/login", json={"login_name": name, "password": "wrong"}).status_code == 401
    blocked = browser.post("/api/auth/login", json={"login_name": name, "password": "synthetic-admin-password"})
    assert blocked.status_code == 429
    with sqlite3.connect(database) as db:
        blocked_until = db.execute("SELECT blocked_until FROM login_backoff WHERE login_name = ?", (name,)).fetchone()[0]
        assert 590 <= blocked_until - time.time() <= 600
        db.execute("UPDATE login_backoff SET blocked_until = 0 WHERE login_name = ?", (name,))
    if name == "admin":
        login(browser, "admin", "synthetic-admin-password")
        with sqlite3.connect(database) as db:
            assert db.execute("SELECT COUNT(*) FROM login_backoff WHERE login_name = ?", (name,)).fetchone()[0] == 0
    else:
        assert browser.post("/api/auth/login", json={"login_name": name, "password": "wrong"}).status_code == 401
        with sqlite3.connect(database) as db:
            assert db.execute("SELECT failures FROM login_backoff WHERE login_name = ?", (name,)).fetchone()[0] == 1


def test_login_success_resets_failures(client):
    browser, database = client
    for _ in range(4):
        assert browser.post("/api/auth/login", json={"login_name": "admin", "password": "wrong"}).status_code == 401
    login(browser, "admin", "synthetic-admin-password")
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM login_backoff WHERE login_name = 'admin'").fetchone()[0] == 0


def test_unexpected_error_is_generic_and_not_logged(client, caplog):
    browser, _ = client
    configure_privacy_logging()
    @browser.app.get("/api/test-error")
    def fail():
        logging.getLogger("pypdf._cmap").warning("Synthetic resume private@example.test")
        logging.getLogger("google_genai.models").warning("Synthetic resume private@example.test")
        logging.getLogger("uvicorn.access").warning("Synthetic resume private@example.test")
        raise RuntimeError("Synthetic resume private@example.test")
    response = browser.get("/api/test-error")
    assert response.status_code == 500
    assert "private@example.test" not in response.text
    assert "Traceback" not in response.text
    assert "private@example.test" not in caplog.text


def test_job_validation_versions_and_deletion(client):
    browser, database = client
    create_hr(browser)
    headers = login(browser, "hr", "synthetic-hr-password")
    payload = {"title": "Engineer", "skills": job_skills(browser, "C++", "Python"), "min_experience_years": 1, "max_experience_years": 4}
    assert browser.post("/api/jobs", headers=headers, json={**payload, "max_experience_years": 0}).status_code == 422
    assert browser.post("/api/jobs", headers=headers, json={**payload, "skills": [payload["skills"][1]] * 2}).status_code == 422
    created = browser.post("/api/jobs", headers=headers, json=payload)
    assert created.status_code == 201
    job = created.json()
    assert job["version"] == 1
    assert len(browser.get("/api/jobs").json()) == 1

    update = browser.patch(
        f"/api/jobs/{job['id']}", headers=headers,
        json={**payload, "title": "Senior engineer", "expected_version": 1},
    )
    assert update.status_code == 200
    assert update.json()["version"] == 2
    stale = browser.patch(
        f"/api/jobs/{job['id']}", headers=headers,
        json={**payload, "title": "Stale edit", "expected_version": 1},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "STALE_VERSION"
    assert browser.get("/api/jobs").json()[0]["title"] == "Senior engineer"
    assert browser.request(
        "DELETE", f"/api/jobs/{job['id']}", headers=headers, json={"expected_version": 1}
    ).json()["error"]["code"] == "STALE_VERSION"

    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO candidates (id) VALUES ('candidate')")
        db.execute("INSERT INTO applications (id, candidate_id, job_id) VALUES ('application', 'candidate', ?)", (job["id"],))
    blocked = browser.request(
        "DELETE", f"/api/jobs/{job['id']}", headers=headers, json={"expected_version": 2}
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "JOB_HAS_APPLICATIONS"

    empty = browser.post("/api/jobs", headers=headers, json=payload).json()
    assert browser.request(
        "DELETE", f"/api/jobs/{empty['id']}", headers=headers, json={"expected_version": 1}
    ).status_code == 204


def test_foundation_database_constraints(client):
    browser, database = client
    create_hr(browser)
    headers = login(browser, "hr", "synthetic-hr-password")
    job = browser.post("/api/jobs", headers=headers, json={
        "title": "Engineer", "skills": job_skills(browser, "Python"), "min_experience_years": 0, "max_experience_years": 1,
    }).json()
    with sqlite3.connect(database) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("INSERT INTO candidates (id, email_normalized) VALUES ('one', 'sample@example.test')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO candidates (id, email_normalized) VALUES ('two', 'sample@example.test')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE job_skills SET weight = 0 WHERE job_id = ?", (job["id"],))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO applications (id, candidate_id, job_id, status) VALUES ('bad', 'one', ?, 'Unknown')", (job["id"],))
        db.execute("INSERT INTO applications (id, candidate_id, job_id) VALUES ('first', 'one', ?)", (job["id"],))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO applications (id, candidate_id, job_id) VALUES ('duplicate', 'one', ?)", (job["id"],))
        assert db.execute("SELECT version, status FROM applications WHERE id = 'first'").fetchone() == (1, "New")


def test_seed_is_idempotent_and_job_persists_after_restart(client):
    browser, database = client
    create_hr(browser)
    headers = login(browser, "hr", "synthetic-hr-password")
    job = browser.post("/api/jobs", headers=headers, json={
        "title": "Persistent job", "skills": job_skills(browser, "Python"), "min_experience_years": 0, "max_experience_years": 1,
    }).json()
    assert seed_admin(database, "other-admin", "synthetic-other-password") is False
    with TestClient(create_app(database)) as restarted:
        login(restarted, "hr", "synthetic-hr-password")
        assert restarted.get("/api/jobs").json()[0]["id"] == job["id"]


def test_saved_jobs_are_private_and_removed_with_deleted_jobs(client):
    browser, _ = client
    _, admin_headers = create_hr(browser)
    seed_legacy_hr(browser, "second-hr", "synthetic-second-password", "Second HR")
    assert browser.get("/api/jobs/saved").status_code == 403
    headers = login(browser, "hr", "synthetic-hr-password")
    job = browser.post("/api/jobs", headers=headers, json={
        "title": "Shared job", "skills": job_skills(browser, "Python"),
        "min_experience_years": 0, "max_experience_years": 1,
    }).json()
    url = f"/api/jobs/{job['id']}/saved"
    assert browser.put(url).status_code == 403
    assert browser.put(url, headers=headers).status_code == 204
    assert browser.put(url, headers=headers).status_code == 204
    assert [item["id"] for item in browser.get("/api/jobs/saved").json()] == [job["id"]]
    with TestClient(browser.app) as second:
        second_headers = login(second, "second-hr", "synthetic-second-password")
        assert second.get("/api/jobs/saved").json() == []
        assert second.delete(url, headers=second_headers).status_code == 204
        assert len(browser.get("/api/jobs/saved").json()) == 1
        assert second.put(url, headers=second_headers).status_code == 204
        assert browser.delete(url, headers=headers).status_code == 204
        assert browser.get("/api/jobs/saved").json() == []
        assert len(second.get("/api/jobs/saved").json()) == 1
        assert browser.request("DELETE", f"/api/jobs/{job['id']}", headers=headers,
                               json={"expected_version": 1}).status_code == 204
        assert second.get("/api/jobs/saved").json() == []
        assert second.put(url, headers=second_headers).status_code == 404
    with TestClient(browser.app) as anonymous:
        assert anonymous.get("/api/jobs/saved").status_code == 401


def test_shared_jobs_and_stale_edit_across_hr_sessions(client):
    browser, _ = client
    _, admin_headers = create_hr(browser)
    seed_legacy_hr(browser, "second-hr", "synthetic-second-password", "Second HR")
    first_headers = login(browser, "hr", "synthetic-hr-password")
    payload = {"title": "Shared job", "skills": job_skills(browser, "Python"), "min_experience_years": 0, "max_experience_years": 1}
    created = browser.post("/api/jobs", headers=first_headers, json=payload).json()
    with TestClient(browser.app) as second:
        second_headers = login(second, "second-hr", "synthetic-second-password")
        observed = second.get("/api/jobs").json()[0]
        assert observed["id"] == created["id"]
        assert browser.patch(f"/api/jobs/{created['id']}", headers=first_headers, json={
            **payload, "title": "First saved", "expected_version": observed["version"],
        }).status_code == 200
        stale = second.patch(f"/api/jobs/{created['id']}", headers=second_headers, json={
            **payload, "title": "Second stale", "expected_version": observed["version"],
        })
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "STALE_VERSION"
        assert second.get("/api/jobs").json()[0]["title"] == "First saved"


def test_role_change_requires_password_revokes_sessions_and_audits(client):
    browser, database = client
    hr_id, headers = create_hr(browser)
    admin_id = browser.get("/api/auth/me").json()["id"]
    url = f"/api/admin/users/{hr_id}/role"
    payload = {"role": "admin", "password": "synthetic-admin-password", "confirmed": True}
    with TestClient(browser.app) as first, TestClient(browser.app) as second:
        login(first, "hr", "synthetic-hr-password")
        login(second, "hr", "synthetic-hr-password")
        assert first.get("/api/admin/users").status_code == 403
        assert first.patch(url, json=payload).status_code == 403
        assert browser.patch(url, headers=headers, json={**payload, "password": "wrong"}).status_code == 401
        assert first.get("/api/jobs").status_code == 200
        assert browser.patch(url, headers=headers, json={**payload, "confirmed": False}).status_code == 422
        assert browser.patch(url, headers=headers, json=payload).status_code == 200
        assert first.get("/api/auth/me").status_code == 401
        assert second.get("/api/auth/me").status_code == 401
        login(first, "hr", "synthetic-hr-password")
        assert browser.patch(url, headers=headers, json=payload).status_code == 409
        assert first.get("/api/auth/me").status_code == 200
        assert first.get("/api/admin/users").status_code == 200
        assert first.get("/api/applications").status_code == 403
        assert first.get("/api/applications/example").status_code == 403
        assert first.get("/api/applications/example/resume").status_code == 403
        assert browser.patch(url, headers=headers, json={**payload, "role": "hr"}).status_code == 200
        assert first.get("/api/auth/me").status_code == 401
        login(first, "hr", "synthetic-hr-password")
        assert first.get("/api/jobs").status_code == 200
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT real_name, role FROM users WHERE id = ?", (hr_id,)).fetchone() == ("Synthetic HR", "hr")
        events = db.execute("SELECT actor_user_id, target_id, changes_json FROM audit_events WHERE action = 'USER_ROLE_CHANGED' ORDER BY rowid").fetchall()
    assert len(events) == 2
    assert all(event[0] == admin_id and event[1] == hr_id for event in events)
    assert [json.loads(event[2]) for event in events] == [
        {"old_role": "hr", "new_role": "admin"}, {"old_role": "admin", "new_role": "hr"}]
    audit = browser.get("/api/admin/audit", params={"action": "USER_ROLE_CHANGED"}).json()
    assert any(event["item"] == "Synthetic HR" and "Admin" in event["change_label"] for event in audit)
    assert all(event["created_at"] for event in audit)
    assert "synthetic-admin-password" not in str(audit)
    assert browser.get("/api/admin/reports/hired").status_code == 404


def test_admin_self_protection_and_activation(client):
    browser, database = client
    hr_id, headers = create_hr(browser)
    admin_id = browser.get("/api/auth/me").json()["id"]
    role = {"role": "hr", "password": "synthetic-admin-password", "confirmed": True}
    assert browser.patch(f"/api/admin/users/{admin_id}/role", headers=headers, json=role).status_code == 409
    assert browser.patch(f"/api/admin/users/{admin_id}/active", headers=headers,
                         json={"is_active": False}).status_code == 409
    assert browser.patch(f"/api/admin/users/{hr_id}/active", headers=headers,
                         json={"is_active": False}).status_code == 200
    assert browser.patch(f"/api/admin/users/{hr_id}/role", headers=headers,
                         json={**role, "role": "admin"}).status_code == 409
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1").fetchone()[0] == 1


def test_simultaneous_admin_demotions_cannot_remove_both(client):
    browser, database = client
    first_headers = login(browser, "admin", "synthetic-admin-password")
    first_id = browser.get("/api/auth/me").json()["id"]
    second_id = seed_legacy_hr(browser, "second-admin", "synthetic-admin-password", "Second Admin")
    with sqlite3.connect(database) as db:
        db.execute("UPDATE users SET role = 'admin' WHERE id = ?", (second_id,))
    barrier = threading.Barrier(2)
    with TestClient(browser.app) as second:
        second_headers = login(second, "second-admin", "synthetic-admin-password")
        def demote(args):
            actor, headers, target = args
            barrier.wait(timeout=10)
            return actor.patch(f"/api/admin/users/{target}/role", headers=headers,
                               json={"role": "hr", "password": "synthetic-admin-password", "confirmed": True}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(demote, [(browser, first_headers, second_id),
                                             (second, second_headers, first_id)]))
    assert results.count(200) == 1
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM audit_events WHERE action = 'USER_ROLE_CHANGED'").fetchone()[0] == 1


def test_role_change_validation_backoff_and_rollback(client, caplog):
    browser, database = client
    hr_id, headers = create_hr(browser)
    endpoint = f"/api/admin/users/{hr_id}/role"
    payload = {"role": "admin", "password": "synthetic-admin-password", "confirmed": True}
    with sqlite3.connect(database) as db:
        db.execute("UPDATE users SET work_email = 'admin@example.test', "
                   "work_email_normalized = 'admin@example.test' WHERE login_name = 'admin'")
    with TestClient(browser.app) as hr:
        login(hr, "hr", "synthetic-hr-password")
        for invalid in (
            {**payload, "confirmed": 1}, {**payload, "role": "owner"},
            {**payload, "extra": True}, {**payload, "password": ""},
        ):
            assert browser.patch(endpoint, headers=headers, json=invalid).status_code == 422
        assert browser.patch(endpoint, json=payload).status_code == 403
        with sqlite3.connect(database) as db:
            db.execute("""CREATE TRIGGER reject_role_audit BEFORE INSERT ON audit_events
                          WHEN NEW.action = 'USER_ROLE_CHANGED'
                          BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END""")
        with TestClient(browser.app, raise_server_exceptions=False) as failing:
            failing.cookies.update(browser.cookies)
            assert failing.patch(endpoint, headers=headers, json=payload).status_code == 500
        assert hr.get("/api/jobs").status_code == 200
        with sqlite3.connect(database) as db:
            assert db.execute("SELECT role FROM users WHERE id = ?", (hr_id,)).fetchone()[0] == "hr"
            db.execute("DROP TRIGGER reject_role_audit")
        for _ in range(5):
            assert browser.patch(endpoint, headers=headers,
                                 json={**payload, "password": "synthetic-hr-password"}).status_code == 401
        assert browser.patch(endpoint, headers=headers, json=payload).status_code == 429
        with TestClient(browser.app) as other:
            assert other.post("/api/auth/login", json={"login_name": "admin@example.test",
                                                      "password": payload["password"]}).status_code == 429
        assert hr.get("/api/jobs").status_code == 200
    assert "synthetic-admin-password" not in caplog.text
    assert "synthetic-hr-password" not in caplog.text


def test_admin_activation_and_mixed_concurrent_changes(client):
    browser, database = client
    first_headers = login(browser, "admin", "synthetic-admin-password")
    first_id = browser.get("/api/auth/me").json()["id"]
    second_id = seed_legacy_hr(browser, "second-admin", "synthetic-admin-password", "Second Admin")
    with sqlite3.connect(database) as db:
        db.execute("UPDATE users SET role = 'admin' WHERE id = ?", (second_id,))
    accounts = browser.get("/api/admin/users").json()
    assert {row["role"] for row in accounts} == {"admin"}
    assert all({"id", "login_name", "real_name", "role", "is_active", "last_activity"} <= set(row)
               and "password_hash" not in row for row in accounts)
    assert browser.patch(f"/api/admin/hr-users/{second_id}", headers=first_headers,
                         json={"is_active": False}).status_code == 404
    assert browser.patch(f"/api/admin/users/{second_id}/active", headers=first_headers,
                         json={"is_active": False}).status_code == 200
    assert browser.patch(f"/api/admin/users/{second_id}/active", headers=first_headers,
                         json={"is_active": True}).status_code == 200
    barrier = threading.Barrier(2)
    with TestClient(browser.app) as second:
        second_headers = login(second, "second-admin", "synthetic-admin-password")
        def mutate(args):
            actor, headers, target, action = args
            barrier.wait(timeout=10)
            body = ({"role": "hr", "password": "synthetic-admin-password", "confirmed": True}
                    if action == "role" else {"is_active": False})
            return actor.patch(f"/api/admin/users/{target}/{action}", headers=headers, json=body).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(mutate, [(browser, first_headers, second_id, "active"),
                                             (second, second_headers, first_id, "role")]))
        if results[0] == 200:
            assert second.get("/api/auth/me").status_code == 401
            assert browser.get("/api/auth/me").status_code == 200
        else:
            assert browser.get("/api/auth/me").status_code == 401
            assert second.get("/api/auth/me").status_code == 200
    assert results.count(200) == 1
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1").fetchone()[0] == 1
        role_count = db.execute("SELECT COUNT(*) FROM audit_events WHERE action = 'USER_ROLE_CHANGED'").fetchone()[0]
        deactivated_count = db.execute(
            "SELECT COUNT(*) FROM audit_events WHERE action = 'USER_DEACTIVATED'").fetchone()[0]
        assert role_count + deactivated_count == 2  # Includes the earlier deactivation/reactivation check.


@pytest.mark.parametrize("change", ["session", "role", "password"])
def test_role_change_rechecks_actor_after_password_verification(client, monkeypatch, change):
    browser, database = client
    hr_id, headers = create_hr(browser)
    actor_id = browser.get("/api/auth/me").json()["id"]
    original = admin_api.authenticate_login

    def authenticate_then_change(db, name, password):
        result = original(db, name, password)
        with db:
            if change == "session":
                db.execute("DELETE FROM sessions WHERE user_id = ?", (actor_id,))
            elif change == "role":
                db.execute("UPDATE users SET role = 'hr' WHERE id = ?", (actor_id,))
            else:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                           (password_hash.hash("synthetic-new-password"), actor_id))
        return result

    monkeypatch.setattr(admin_api, "authenticate_login", authenticate_then_change)
    with TestClient(browser.app) as hr:
        login(hr, "hr", "synthetic-hr-password")
        response = browser.patch(f"/api/admin/users/{hr_id}/role", headers=headers,
                                 json={"role": "admin", "password": "synthetic-admin-password", "confirmed": True})
        assert response.status_code == 401
        assert hr.get("/api/jobs").status_code == 200
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT role FROM users WHERE id = ?", (hr_id,)).fetchone()[0] == "hr"
        assert db.execute("SELECT COUNT(*) FROM audit_events WHERE action = 'USER_ROLE_CHANGED'").fetchone()[0] == 0


def test_login_session_and_role_change_are_serialized(client, monkeypatch):
    browser, _ = client
    hr_id, headers = create_hr(browser)
    verified = threading.Event()
    release = threading.Event()
    original = auth_api.authenticate_login_in_transaction

    def wait_after_verification(db, name, password):
        result = original(db, name, password)
        if name == "hr":
            verified.set()
            assert release.wait(timeout=10)
        return result

    monkeypatch.setattr(auth_api, "authenticate_login_in_transaction", wait_after_verification)
    with TestClient(browser.app) as hr, ThreadPoolExecutor(max_workers=2) as pool:
        login_future = pool.submit(hr.post, "/api/auth/login",
                                   json={"login_name": "hr", "password": "synthetic-hr-password"})
        assert verified.wait(timeout=10)
        role_future = pool.submit(browser.patch, f"/api/admin/users/{hr_id}/role", headers=headers,
                                  json={"role": "admin", "password": "synthetic-admin-password", "confirmed": True})
        release.set()
        assert login_future.result(timeout=10).status_code == 200
        assert role_future.result(timeout=10).status_code == 200
        assert hr.get("/api/auth/me").status_code == 401
