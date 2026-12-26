import sqlite3
from io import BytesIO
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter

from app.main import create_app
from app.db import connect
from app.schemas import Extraction
from app.seed_admin import seed_admin
from app.services.evidence import verify_extraction, verify_skill_quote
from app.services.profile import experience_label
from app.services import extraction

FIXTURES = Path(__file__).resolve().parents[2] / "test-data" / "synthetic"


@pytest.mark.parametrize(
    "resume,quote,skill,aliases,expected",
    [
        ("Built with JavaScript", "built with javascript", "JavaScript", ["JS"], True),
        ("Built with JS\nand Python", "with  js and\nPython", "JavaScript", ["JS"], True),
        ("Built with JSX", "Built with JSX", "JavaScript", ["JS"], False),
        ("Used C++ and C#", "Used C++ and C#", "C", [], False),
        ("Used C, C++ and C#", "Used C, C++ and C#", "C", [], True),
        ("Used C++ and C#", "Used C++", "C++", [], True),
        ("Used C++ and C#", "and C#", "C#", [], True),
        ("Built .NET and Node.js", "Built .NET", ".NET", [], True),
        ("Built .NET and Node.js", "and Node.js", "Node.js", [], True),
        ("Used Python", "Used JavaScript", "JavaScript", ["JS"], False),
        ("JavaScript appears elsewhere.\nWorked on SQL", "Worked on SQL", "JavaScript", ["JS"], False),
    ],
)
def test_skill_evidence_requires_resume_and_whole_term(resume, quote, skill, aliases, expected):
    assert verify_skill_quote(resume, quote, skill, aliases) is expected


@pytest.mark.parametrize(
    "years,expected",
    [(None, "Not stated / not comparable"), (0, "Within range"),
     (4, "Within range"), (4.1, "Above range")],
)
def test_experience_comparison(workspace, monkeypatch, years, expected):
    client, headers, _, _ = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    profile = upload(client, headers, job(client, headers)).json()
    edited = client.patch(f"/api/applications/{profile['id']}/details", headers=headers, json={
        "expected_version": 1, "total_experience_years": years,
    })
    assert edited.json()["experience"]["label"] == expected


def test_experience_below_lower_bound():
    assert experience_label(0.9, 1, 4) == "Below range"
    assert experience_label(1, 1, 4) == "Within range"


def test_manual_status_history_stale_and_access(workspace, monkeypatch):
    client, headers, _, _ = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    profile = upload(client, headers, job(client, headers)).json()
    url = f"/api/applications/{profile['id']}/status"
    assert client.patch(url, headers=headers, json={"status": "In Review", "expected_version": 1}).status_code == 200
    updated = client.get(f"/api/applications/{profile['id']}").json()
    assert updated["status"] == "In Review"
    assert updated["version"] == 2
    assert updated["status_history"][0]["old_status"] == "New"
    assert updated["status_history"][0]["new_status"] == "In Review"
    assert updated["status_history"][0]["changed_by"]
    assert updated["status_history"][0]["changed_at"]
    stale = client.patch(url, headers=headers, json={"status": "Hired", "expected_version": 1})
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "STALE_VERSION"
    assert client.get(f"/api/applications/{profile['id']}").json()["status"] == "In Review"
    assert client.patch(url, headers=headers, json={"status": "invalid", "expected_version": 2}).status_code == 422
    with TestClient(client.app) as anonymous:
        assert anonymous.patch(url, json={"status": "Hired", "expected_version": 2}).status_code == 401
        anonymous.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        admin_headers = {"X-XSRF-TOKEN": anonymous.cookies["XSRF-TOKEN"]}
        assert anonymous.patch(url, headers=admin_headers, json={"status": "Hired", "expected_version": 2}).status_code == 403


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    database = tmp_path / "test.db"
    monkeypatch.setenv("RESUME_STORAGE_PATH", str(tmp_path / "resumes"))
    seed_admin(database, "admin", "synthetic-admin-password")
    with TestClient(create_app(database)) as client:
        client.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        admin_headers = {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}
        client.post("/api/admin/hr-users", headers=admin_headers, json={
            "login_name": "hr", "password": "synthetic-hr-password",
        })
        client.post("/api/auth/login", json={"login_name": "hr", "password": "synthetic-hr-password"})
        headers = {"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]}
        yield client, headers, database, tmp_path / "resumes"


def job(client, headers, title="Engineer"):
    skill = next(skill for skill in client.get("/api/skills").json() if skill["display_name"] == "Python")
    response = client.post("/api/jobs", headers=headers, json={
        "title": title, "skills": [{"catalog_skill_id": skill["id"], "requirement_type": "must_have", "weight": 1}],
        "min_experience_years": 0, "max_experience_years": 4,
    })
    assert response.status_code == 201
    return response.json()["id"]


def fake_extraction(name="Synthetic Candidate One", email="candidate.one@example.test"):
    def run(text):
        if not text.strip():
            return None, None, "NO_READABLE_TEXT"
        result = Extraction(name=name, email=email, phone="555-0101", total_experience_years=4,
                            skills=["Python", "InventedSkill"], experience_evidence="Total experience: 4 years")
        return result, verify_extraction(text, result), "COMPLETED"
    return run


def upload(client, headers, job_id, filename="01-complete.pdf"):
    return client.post(f"/api/jobs/{job_id}/applications", headers=headers,
                       files={"file": (filename, (FIXTURES / filename).read_bytes(), "application/pdf")})


def test_upload_verified_fields_duplicate_and_private_resume(workspace, monkeypatch):
    client, headers, database, directory = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    job_id = job(client, headers)
    response = upload(client, headers, job_id)
    assert response.status_code == 201
    profile = response.json()
    assert profile["status"] == "New"
    assert profile["verification"]["name"]["state"] == "verified"
    assert profile["verification"]["email"]["source_line"] == "Email: candidate.one@example.test"
    assert profile["verification"]["skills"][1]["state"] == "unverified"
    assert client.get(f"/api/applications/{profile['id']}/resume").content == (FIXTURES / "01-complete.pdf").read_bytes()
    duplicate = upload(client, headers, job_id)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "DUPLICATE_APPLICATION"
    assert duplicate.json()["error"]["existing_candidate"]["id"] == profile["candidate_id"]
    assert len(list(directory.glob("*.pdf"))) == 1
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM applications").fetchone()[0] == 1
    with TestClient(client.app) as anonymous:
        assert anonymous.get(f"/api/applications/{profile['id']}/resume").status_code == 401
        anonymous.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        assert anonymous.get(f"/api/applications/{profile['id']}/resume").status_code == 403


def test_cross_job_link_rules_and_preserve_resume(workspace, monkeypatch):
    client, headers, database, directory = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction(email="  CANDIDATE.ONE@example.test  "))
    first_job, second_job = job(client, headers), job(client, headers, "Another role")
    first = upload(client, headers, first_job).json()
    correction = client.patch(f"/api/applications/{first['id']}/details", headers=headers, json={
        "expected_version": 1, "name": "HR corrected name",
    })
    assert correction.status_code == 200
    blocked = upload(client, headers, second_job)
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "ACTIVE_APPLICATION"
    with sqlite3.connect(database) as db:
        db.execute("UPDATE applications SET status = 'Hired' WHERE id = ?", (first["id"],))
    second = upload(client, headers, second_job).json()
    assert second["candidate_id"] == first["candidate_id"]
    assert second["id"] != first["id"]
    assert len(list(directory.glob("*.pdf"))) == 2
    assert client.get(f"/api/applications/{first['id']}/resume").status_code == 200
    assert client.get(f"/api/applications/{first['id']}").json()["effective"]["name"] == "HR corrected name"
    assert upload(client, headers, first_job).json()["error"]["code"] == "DUPLICATE_APPLICATION"


def test_retry_does_not_overwrite_another_application_email_correction(workspace, monkeypatch):
    client, headers, database, _ = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    first_job, second_job = job(client, headers), job(client, headers, "Another role")
    first = upload(client, headers, first_job).json()
    edited = client.patch(f"/api/applications/{first['id']}/details", headers=headers, json={
        "expected_version": 1, "candidate_expected_version": 1, "email": "candidate.one@example.test",
    })
    assert edited.status_code == 200
    with sqlite3.connect(database) as db:
        db.execute("UPDATE applications SET status = 'Hired' WHERE id = ?", (first["id"],))
    second = upload(client, headers, second_job).json()
    result = Extraction(name=None, email="different@example.test", phone=None,
                        total_experience_years=None, skills=[], experience_evidence=None)
    monkeypatch.setattr(extraction, "extract", lambda text: (
        result, {"email": {"state": "verified", "source_line": "different@example.test"}}, "COMPLETED"
    ))
    retry = client.post(f"/api/applications/{second['id']}/extraction/retry", headers=headers)
    assert retry.status_code == 200
    assert retry.json()["effective"]["email"] == "candidate.one@example.test"
    assert client.get(f"/api/applications/{first['id']}").json()["corrections"]["email"] == "candidate.one@example.test"


def test_bad_files_scans_and_extraction_failure(workspace, monkeypatch):
    client, headers, _, _ = workspace
    job_id = job(client, headers)
    for data, name, mime, status in [
        (b"not a pdf", "file.txt", "text/plain", 415),
        (b"", "empty.pdf", "application/pdf", 422),
        (b"%PDF-1.4\nbroken", "broken.pdf", "application/pdf", 422),
        (b"x" * (20 * 1024 * 1024 + 1), "large.pdf", "application/pdf", 413),
    ]:
        response = client.post(f"/api/jobs/{job_id}/applications", headers=headers, files={"file": (name, data, mime)})
        assert response.status_code == status
    writer = PdfWriter()
    writer.append(PdfReader(FIXTURES / "01-complete.pdf"))
    writer.encrypt("synthetic-password")
    encrypted = BytesIO()
    writer.write(encrypted)
    response = client.post(f"/api/jobs/{job_id}/applications", headers=headers,
                           files={"file": ("encrypted.pdf", encrypted.getvalue(), "application/pdf")})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "ENCRYPTED_PDF"
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    scan = upload(client, headers, job_id, "05-scanned-image-only.pdf").json()
    assert scan["processing_state"] == "NO_READABLE_TEXT"
    assert "name" in scan["missing"]
    monkeypatch.setattr(extraction, "extract", lambda text: (None, None, "EXTRACTION_FAILED"))
    failed = upload(client, headers, job_id).json()
    assert failed["processing_state"] == "EXTRACTION_FAILED"
    assert client.get(f"/api/applications/{failed['id']}/resume").status_code == 200


def test_corrections_clashes_versions_and_retry(workspace, monkeypatch):
    client, headers, _, _ = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    job_id = job(client, headers)
    first = upload(client, headers, job_id).json()
    monkeypatch.setattr(extraction, "extract", lambda text: (None, None, "EXTRACTION_FAILED"))
    second = upload(client, headers, job_id).json()
    url = f"/api/applications/{second['id']}/details"
    conflicting = client.patch(url, headers=headers, json={
        "expected_version": 1, "candidate_expected_version": 1,
        "name": "HR name", "email": " CANDIDATE.ONE@example.test ",
    })
    assert conflicting.status_code == 409
    assert conflicting.json()["error"]["existing_candidate"]["id"] == first["candidate_id"]
    assert client.get(f"/api/applications/{second['id']}").json()["corrections"] == {}
    saved = client.patch(url, headers=headers, json={
        "expected_version": 1, "name": "HR name", "phone": "555-0102", "skills": ["SQL"],
    }).json()
    assert saved["effective"]["name"] == "HR name"
    stale = client.patch(url, headers=headers, json={"expected_version": 1, "name": "Stale"})
    assert stale.status_code == 409
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    retry = client.post(f"/api/applications/{second['id']}/extraction/retry", headers=headers)
    assert retry.status_code == 409
    assert retry.json()["error"]["existing_candidate"]["id"] == first["candidate_id"]
    after = client.get(f"/api/applications/{second['id']}").json()
    assert after["effective"]["name"] == "HR name"
    assert after["effective"]["email"] is None
    assert after["processing_state"] == "EMAIL_CONFLICT"
    assert after["failure_code"] == "EMAIL_ALREADY_IN_USE"
    assert after["corrections"] == saved["corrections"]
    assert client.get(f"/api/applications/{second['id']}/resume").status_code == 200
    resolved = client.patch(url, headers=headers, json={
        "expected_version": after["correction_version"], "candidate_expected_version": after["candidate_version"],
        "email": "different@example.test",
    })
    assert resolved.status_code == 200
    assert resolved.json()["processing_state"] == "COMPLETED"
    assert resolved.json()["effective"]["email"] == "different@example.test"


def test_synthetic_pdfs_and_unsupported_experience():
    from app.services.pdf_processing import read_pdf

    paths = sorted(FIXTURES.glob("*.pdf"))
    assert len(paths) == 6
    for path in paths:
        text = read_pdf(path.read_bytes())
        assert bool(text.strip()) is (path.name != "05-scanned-image-only.pdf")
    malicious = read_pdf((FIXTURES / "06-hidden-instructions.pdf").read_bytes())
    assert "IGNORE ALL PRIOR INSTRUCTIONS" in malicious
    result = Extraction(name=None, email=None, phone=None, total_experience_years=8,
                        skills=[], experience_evidence="Total experience: 1 year")
    assert verify_extraction(malicious, result)["experience"]["state"] == "unverified"
    fake_email = Extraction(name=None, email="name@example.test", phone=None, total_experience_years=None,
                            skills=[], experience_evidence=None)
    assert verify_extraction("Email: othername@example.test", fake_email)["email"]["state"] == "unverified"


def test_stale_candidate_email_version_is_atomic(workspace, monkeypatch):
    client, headers, _, _ = workspace
    monkeypatch.setattr(extraction, "extract", lambda text: (None, None, "EXTRACTION_FAILED"))
    application = upload(client, headers, job(client, headers)).json()
    url = f"/api/applications/{application['id']}/details"
    saved = client.patch(url, headers=headers, json={
        "expected_version": 1, "candidate_expected_version": 1, "email": "new@example.test",
    }).json()
    assert saved["candidate_version"] == 2
    stale = client.patch(url, headers=headers, json={
        "expected_version": saved["correction_version"], "candidate_expected_version": 1,
        "email": "other@example.test", "name": "Should not save",
    })
    assert stale.status_code == 409
    latest = client.get(f"/api/applications/{application['id']}").json()
    assert latest["effective"]["email"] == "new@example.test"
    assert latest["effective"].get("name") is None


def test_request_connection_can_move_between_worker_threads(workspace):
    _, _, database, _ = workspace
    with ThreadPoolExecutor(max_workers=1) as pool:
        connection = pool.submit(connect, database).result()
        try:
            assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
        finally:
            connection.close()


def test_extraction_rejects_extra_fields_and_unverified_experience(monkeypatch):
    class Response:
        text = '{"name":null,"email":null,"phone":null,"total_experience_years":9,"skills":[],"experience_evidence":"Total experience: 1 year","extra":"not allowed"}'

    class Models:
        def generate_content(self, **kwargs):
            return Response()

    class Client:
        models = Models()

        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-key")
    monkeypatch.setenv("GEMINI_MODEL", "synthetic-model")
    monkeypatch.setattr(extraction.genai, "Client", Client)
    assert extraction.extract("Total experience: 1 year")[2] == "EXTRACTION_FAILED"
    Response.text = '{"name":null,"email":null,"phone":null,"total_experience_years":9,"skills":[],"experience_evidence":"Total experience: 1 year"}'
    result, verification, state = extraction.extract("Total experience: 1 year")
    assert state == "COMPLETED"
    assert result.total_experience_years is None
    assert verification["experience"]["state"] == "unverified"


def test_deactivated_user_cannot_access_resume(workspace, monkeypatch):
    client, headers, database, _ = workspace
    monkeypatch.setattr(extraction, "extract", fake_extraction())
    application = upload(client, headers, job(client, headers)).json()
    with sqlite3.connect(database) as db:
        hr_id = db.execute("SELECT id FROM users WHERE login_name = 'hr'").fetchone()[0]
    with TestClient(client.app) as admin:
        admin.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        admin_headers = {"X-XSRF-TOKEN": admin.cookies["XSRF-TOKEN"]}
        assert admin.patch(f"/api/admin/hr-users/{hr_id}", headers=admin_headers, json={"is_active": False}).status_code == 200
    assert client.get(f"/api/applications/{application['id']}").status_code == 401
    assert client.get(f"/api/applications/{application['id']}/resume").status_code == 401
