import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.security import password_hash
from app.main import create_app
from app.schemas import AccessDecision, AccessRequestInput, HRProfileUpdate
from app.seed_admin import seed_admin


def request_data(**changes):
    return {
        "full_name": "Synthetic Person",
        "work_email": "person@example.test",
        "phone": "+1 (555) 010-1234",
        "employee_id": "EMP-1",
        "department": "Recruitment",
        "designation": "HR",
        "manager_name": "Synthetic Manager",
        "manager_email": "manager@example.test",
        "office_location": None,
        "reason": None,
        "password": "synthetic-password",
        "password_confirmation": "synthetic-password",
        **changes,
    }


@pytest.mark.parametrize("changes", [
    {"full_name": " "},
    {"full_name": "\nSynthetic Person"},
    {"employee_id": "a" * 101},
    {"phone": "123456"},
    {"work_email": "not-an-email"},
    {"work_email": "broken@"},
    {"work_email": "x@example..test"},
    {"manager_email": "not-an-email"},
    {"office_location": "\n"},
    {"password": "short", "password_confirmation": "short"},
    {"password_confirmation": "different-password"},
    {"role": "admin"},
])
def test_request_schema_rejects_invalid_fields(changes):
    with pytest.raises(ValidationError):
        AccessRequestInput.model_validate(request_data(**changes))


def test_request_schema_and_decision_and_profile_validation():
    request = AccessRequestInput.model_validate(request_data(office_location="  ", full_name=" Synthetic Person "))
    assert request.full_name == "Synthetic Person"
    assert request.office_location is None
    with pytest.raises(ValidationError):
        AccessDecision.model_validate({"decision": "Approve", "verified": 1})
    with pytest.raises(ValidationError):
        HRProfileUpdate.model_validate({"phone": None})
    with pytest.raises(ValidationError):
        HRProfileUpdate.model_validate({"employee_id": "different"})
    assert HRProfileUpdate.model_validate({"office_location": ""}).office_location is None


@pytest.fixture
def access_client(tmp_path, monkeypatch):
    database = tmp_path / "access.db"
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "example.test, Another.test")
    seed_admin(database, "admin", "synthetic-admin-password")
    with TestClient(create_app(database), client=("127.0.0.1", 50000)) as client:
        yield client, database


def admin_login(client):
    response = client.post("/api/auth/login", json={
        "login_name": "admin", "password": "synthetic-admin-password",
    })
    assert response.status_code == 200
    return {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}


def test_rate_limit_counts_before_validation_and_rejects_forwarded_headers(access_client):
    client, database = access_client
    assert client.post("/api/access-requests", headers={"X-Forwarded-For": "192.0.2.1"}).status_code == 503
    for _ in range(5):
        assert client.post("/api/access-requests", content="bad json").status_code != 429
    assert client.post("/api/access-requests", content="bad json").status_code == 429
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_request_attempts").fetchone()[0] == 6
        db.execute("UPDATE access_request_attempts SET attempted_at = ?", (time.time() - 601,))
    assert client.post("/api/access-requests", content="bad json").status_code != 429


def test_admin_legacy_profile_domains_and_availability(access_client, monkeypatch):
    client, database = access_client
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role) VALUES (?, ?, ?, 'hr')",
            ("legacy", "legacy", password_hash.hash("synthetic-legacy-password")),
        )
    headers = admin_login(client)
    config = client.get("/api/admin/access-requests").json()
    assert config["domains_configured"] is True
    assert "example.test" not in str(config)
    url = "/api/admin/hr-users/legacy"
    assert client.patch(url, headers=headers, json={"work_email": "hr@sub.example.test"}).status_code == 422
    assert client.patch(url, headers=headers, json={"manager_email": "mgr@other.test"}).status_code == 422
    assert client.patch(url, headers=headers, json={"work_email": "HR@EXAMPLE.TEST"}).status_code == 200
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "")
    assert client.get("/api/admin/access-requests").json()["domains_configured"] is False
    assert client.patch(url, headers=headers, json={"manager_email": "mgr@example.test"}).status_code == 503
    assert client.patch(url, headers=headers, json={"real_name": "Synthetic HR"}).status_code == 200


def test_submission_is_pending_non_enumerating_and_cannot_sign_in(access_client):
    client, database = access_client
    data = request_data()
    accepted = client.post("/api/access-requests", json=data)
    assert accepted.status_code == 202
    duplicate_email = client.post("/api/access-requests", json=request_data(
        work_email="PERSON@EXAMPLE.TEST", employee_id="different",
    ))
    duplicate_employee = client.post("/api/access-requests", json=request_data(
        work_email="other@example.test", employee_id="emp-1",
    ))
    assert (duplicate_email.status_code, duplicate_email.json()) == (accepted.status_code, accepted.json())
    assert (duplicate_employee.status_code, duplicate_employee.json()) == (accepted.status_code, accepted.json())
    assert client.post("/api/auth/login", json={
        "login_name": data["work_email"], "password": data["password"],
    }).status_code == 401
    with sqlite3.connect(database) as db:
        rows = db.execute("SELECT status, password_hash FROM access_requests").fetchall()
        assert len(rows) == 1 and rows[0][0] == "Pending"
        assert rows[0][1] != data["password"] and password_hash.verify(data["password"], rows[0][1])
        audits = db.execute("SELECT action, changes_json FROM audit_events WHERE action = 'HR_REQUEST_SUBMITTED'").fetchall()
        assert len(audits) == 1 and data["phone"] not in str(audits)


def test_submission_with_existing_account_has_same_response(access_client):
    client, database = access_client
    with sqlite3.connect(database) as db:
        db.execute(
            """INSERT INTO users (id, login_name, password_hash, role, employee_id, employee_id_normalized)
               VALUES (?, ?, ?, 'hr', ?, ?)""",
            ("existing", "account@example.test", password_hash.hash("synthetic-existing-password"),
             "STAFF-8", "staff-8"),
        )
    accepted = client.post("/api/access-requests", json=request_data())
    email_duplicate = client.post("/api/access-requests", json=request_data(
        work_email="ACCOUNT@EXAMPLE.TEST", employee_id="another",
    ))
    id_duplicate = client.post("/api/access-requests", json=request_data(
        work_email="another@example.test", employee_id="staff-8",
    ))
    assert (email_duplicate.status_code, email_duplicate.json()) == (accepted.status_code, accepted.json())
    assert (id_duplicate.status_code, id_duplicate.json()) == (accepted.status_code, accepted.json())
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_requests").fetchone()[0] == 1


@pytest.mark.parametrize("changes", [
    {"work_email": "person@sub.example.test"},
    {"manager_email": "manager@other.test"},
    {"password_confirmation": "wrong"},
    {"role": "admin"},
])
def test_submission_rejects_invalid_data_and_domains(access_client, changes):
    client, database = access_client
    assert client.post("/api/access-requests", json=request_data(**changes)).status_code == 422
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_requests").fetchone()[0] == 0


def test_submission_rejects_missing_domain_configuration(access_client, monkeypatch):
    client, database = access_client
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "")
    assert client.post("/api/access-requests", json=request_data()).status_code == 503
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_requests").fetchone()[0] == 0


def test_admin_decisions_approve_reject_and_allow_retry(access_client):
    client, database = access_client
    data = request_data()
    assert client.post("/api/access-requests", json=data).status_code == 202
    assert client.get("/api/admin/access-requests").status_code == 401
    headers = admin_login(client)
    listing = client.get("/api/admin/access-requests").json()
    assert listing["pending_count"] == 1
    pending = listing["requests"][0]
    assert pending["phone"] == data["phone"]
    assert "password" not in str(pending)
    decision_url = f"/api/admin/access-requests/{pending['id']}/decision"
    assert client.post(decision_url, json={"decision": "Approve", "verified": True}).status_code == 403
    assert client.post(decision_url, headers=headers, json={"decision": "Approve", "verified": False}).status_code == 422
    assert client.post(decision_url, headers=headers, json={"decision": "Approve", "verified": True}).status_code == 200
    assert client.post(decision_url, headers=headers, json={"decision": "Approve", "verified": True}).status_code == 409
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT status, password_hash FROM access_requests WHERE id = ?", (pending["id"],)).fetchone() == ("Approved", None)
        assert db.execute("SELECT COUNT(*) FROM users WHERE login_name = ?", (data["work_email"],)).fetchone()[0] == 1
    assert client.post("/api/auth/login", json={"login_name": data["work_email"], "password": data["password"]}).status_code == 200
    assert client.get("/api/admin/access-requests").status_code == 403
    assert client.post(decision_url, headers={"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]},
                       json={"decision": "Reject", "verified": True}).status_code == 403
    admin_login(client)

    rejected = request_data(work_email="rejected@example.test", employee_id="EMP-2")
    assert client.post("/api/access-requests", json=rejected).status_code == 202
    pending = client.get("/api/admin/access-requests").json()["requests"][0]
    headers = {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}
    assert client.post(f"/api/admin/access-requests/{pending['id']}/decision", headers=headers,
                       json={"decision": "Reject", "verified": True}).status_code == 200
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT status, password_hash FROM access_requests WHERE id = ?", (pending["id"],)).fetchone() == ("Rejected", None)
    assert client.post("/api/auth/login", json={
        "login_name": rejected["work_email"], "password": rejected["password"],
    }).status_code == 401
    assert client.post("/api/access-requests", json=rejected).status_code == 202
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_requests WHERE work_email = ?", (rejected["work_email"],)).fetchone()[0] == 2


def test_concurrent_submissions_and_decisions_are_atomic(access_client):
    client, database = access_client
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post("/api/access-requests", json=request_data()), range(2)))
    assert all(response.status_code == 202 for response in responses)
    assert responses[0].json() == responses[1].json()
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM access_requests").fetchone()[0] == 1
    headers = admin_login(client)
    request_id = client.get("/api/admin/access-requests").json()["requests"][0]["id"]
    url = f"/api/admin/access-requests/{request_id}/decision"
    with ThreadPoolExecutor(max_workers=2) as pool:
        decisions = list(pool.map(lambda _: client.post(url, headers=headers,
                                      json={"decision": "Approve", "verified": True}), range(2)))
    assert sorted(response.status_code for response in decisions) == [200, 409]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM users WHERE role = 'hr'").fetchone()[0] == 1


def test_decision_rolls_back_if_audit_fails(access_client, monkeypatch):
    client, database = access_client
    assert client.post("/api/access-requests", json=request_data()).status_code == 202
    headers = admin_login(client)
    request_id = client.get("/api/admin/access-requests").json()["requests"][0]["id"]

    def fail_audit(*args, **kwargs):
        raise sqlite3.OperationalError("synthetic audit failure")

    monkeypatch.setattr("app.db.record_audit", fail_audit)
    response = client.post(f"/api/admin/access-requests/{request_id}/decision", headers=headers,
                           json={"decision": "Approve", "verified": True})
    assert response.status_code == 500
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT status, password_hash IS NOT NULL FROM access_requests").fetchone() == ("Pending", 1)
        assert db.execute("SELECT COUNT(*) FROM users WHERE role = 'hr'").fetchone()[0] == 0


def test_legacy_alias_profile_authorization_and_deactivation(access_client):
    client, database = access_client
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role, real_name) VALUES (?, ?, ?, 'hr', ?)",
            ("legacy", "legacy-login", password_hash.hash("synthetic-legacy-password"), "Legacy HR"),
        )
        db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years, created_by) VALUES ('legacy-job', 'Legacy job', 0, 1, 'legacy')")
    assert client.get("/api/me/hr-profile").status_code == 401
    headers = admin_login(client)
    assert client.get("/api/me/hr-profile").status_code == 403
    update = {"work_email": "legacy@example.test", "employee_id": "OLD-1", "phone": "+1 555 010 1234"}
    assert client.patch("/api/admin/hr-users/legacy", headers=headers, json=update).status_code == 200
    assert client.post("/api/auth/login", json={
        "login_name": "legacy-login", "password": "synthetic-legacy-password",
    }).status_code == 200
    assert client.post("/api/auth/login", json={
        "login_name": "LEGACY@EXAMPLE.TEST", "password": "synthetic-legacy-password",
    }).status_code == 200
    hr_headers = {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}
    profile = client.get("/api/me/hr-profile").json()
    assert profile["id"] == "legacy" and profile["work_email"] == "legacy@example.test"
    assert "password" not in str(profile)
    assert client.get("/api/me/hr-profile/another").status_code == 404
    assert client.patch("/api/me/hr-profile", json={"phone": "+1 555 010 9999"}).status_code == 403
    assert client.patch("/api/me/hr-profile", headers=hr_headers, json={"employee_id": "changed"}).status_code == 422
    assert client.patch("/api/me/hr-profile", headers=hr_headers, json={"phone": "123"}).status_code == 422
    assert client.patch("/api/me/hr-profile", headers=hr_headers,
                        json={"phone": "+1 555 010 9999", "office_location": "Main office"}).status_code == 200
    assert client.get("/api/me/hr-profile").json()["office_location"] == "Main office"
    with TestClient(client.app, client=("127.0.0.2", 50000)) as admin:
        headers = admin_login(admin)
        assert admin.patch("/api/admin/hr-users/legacy", headers=headers, json={"is_active": False}).status_code == 200
    assert client.get("/api/me/hr-profile").status_code == 401
    assert client.post("/api/auth/login", json={
        "login_name": "legacy-login", "password": "synthetic-legacy-password",
    }).status_code == 401
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT created_by FROM jobs WHERE id = 'legacy-job'").fetchone()[0] == "legacy"


def test_legacy_aliases_share_login_backoff_and_avoid_identifier_collisions(access_client):
    client, database = access_client
    with sqlite3.connect(database) as db:
        for user_id, login in (("legacy", "legacy-login"), ("other", "other@example.test"),
                               ("unicode", "JÖHN@example.test")):
            db.execute("INSERT INTO users (id, login_name, password_hash, role) VALUES (?, ?, ?, 'hr')",
                       (user_id, login, password_hash.hash("synthetic-legacy-password")))
    headers = admin_login(client)
    assert client.patch("/api/admin/hr-users/legacy", headers=headers, json={"work_email": "other@example.test"}).status_code == 409
    assert client.patch("/api/admin/hr-users/legacy", headers=headers, json={"work_email": "jöhn@example.test"}).status_code == 409
    assert client.patch("/api/admin/hr-users/legacy", headers=headers, json={"work_email": "legacy@example.test"}).status_code == 200
    for login_name in ("legacy-login", "legacy@example.test", "legacy-login", "LEGACY@EXAMPLE.TEST", "legacy-login"):
        assert client.post("/api/auth/login", json={"login_name": login_name, "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={
        "login_name": "legacy@example.test", "password": "synthetic-legacy-password",
    }).status_code == 429


def test_request_responses_audit_and_logs_do_not_expose_secrets(access_client, caplog):
    client, database = access_client
    data = request_data(reason="synthetic-private-reason")
    invalid = client.post("/api/access-requests", json={**data, "role": "synthetic-private-role"})
    assert invalid.status_code == 422
    for private in (data["password"], data["phone"], data["reason"], "synthetic-private-role"):
        assert private not in invalid.text
        assert private not in caplog.text
    assert client.post("/api/access-requests", json=data).status_code == 202
    headers = admin_login(client)
    listing = client.get("/api/admin/access-requests")
    assert listing.headers["cache-control"] == "no-store"
    assert data["password"] not in listing.text
    request_id = listing.json()["requests"][0]["id"]
    decision = client.post(f"/api/admin/access-requests/{request_id}/decision", headers=headers,
                           json={"decision": "Approve", "verified": True})
    assert decision.status_code == 200 and data["password"] not in decision.text
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT action, target_id, changes_json FROM audit_events WHERE action LIKE 'HR_REQUEST_%'"
        ).fetchall()
        stored_hash = db.execute("SELECT password_hash FROM users WHERE login_name = ?", (data["work_email"],)).fetchone()[0]
    assert {row[0] for row in rows} == {"HR_REQUEST_SUBMITTED", "HR_REQUEST_APPROVED"}
    for private in (data["password"], data["phone"], data["reason"], data["work_email"], stored_hash):
        assert private not in str(rows)
        assert private not in caplog.text
