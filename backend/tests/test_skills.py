import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.core.security import password_hash
from app.db import initialize
from app.main import create_app
from app.models import SCHEMA
from app.seed_admin import seed_admin
from app.services import matching


@pytest.fixture
def client(tmp_path):
    database = tmp_path / "test.db"
    seed_admin(database, "admin", "synthetic-admin-password")
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role, real_name) VALUES (?, ?, ?, 'hr', ?)",
            ("legacy-hr", "hr", password_hash.hash("synthetic-hr-password"), "Synthetic HR"),
        )
    with TestClient(create_app(database)) as browser:
        assert browser.get("/api/skills").status_code == 401
        browser.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        assert browser.get("/api/skills").status_code == 403
        browser.post("/api/auth/login", json={"login_name": "hr", "password": "synthetic-hr-password"})
        yield browser, {"X-XSRF-TOKEN": browser.cookies["XSRF-TOKEN"]}, database


def test_search_create_and_job_validation(client):
    browser, headers, _ = client
    javascript = browser.get("/api/skills", params={"q": " jS "}).json()
    assert [skill["display_name"] for skill in javascript] == ["JavaScript"]
    assert browser.get("/api/skills", params={"q": "PYt"}).json()[0]["display_name"] == "Python"
    added = browser.post("/api/skills", headers=headers, json={"name": "  MySkill  "})
    assert added.status_code == 201
    assert added.json()["display_name"] == "MySkill"
    assert browser.post("/api/skills", headers=headers, json={"name": "myskill"}).json()["id"] == added.json()["id"]
    assert browser.post("/api/skills", headers=headers, json={"name": "JS"}).json()["id"] == javascript[0]["id"]
    assert browser.post("/api/skills", headers=headers, json={"name": " "}).status_code == 422
    assert browser.post("/api/skills", headers=headers, json={"name": "---"}).status_code == 422
    assert browser.post("/api/skills", json={"name": "No XSRF"}).status_code == 403

    skill = {"catalog_skill_id": javascript[0]["id"], "requirement_type": "nice_to_have", "weight": 2}
    payload = {"title": "Engineer", "skills": [skill], "min_experience_years": 0, "max_experience_years": 2}
    assert browser.post("/api/jobs", headers=headers, json={**payload, "skills": []}).status_code == 422
    assert browser.post("/api/jobs", headers=headers, json={**payload, "skills": [skill, skill]}).status_code == 422
    assert browser.post("/api/jobs", headers=headers, json={
        **payload, "skills": [{**skill, "catalog_skill_id": "unknown"}],
    }).status_code == 422
    assert browser.post("/api/jobs", headers=headers, json={
        **payload, "skills": [{**skill, "weight": 0}],
    }).status_code == 422
    assert browser.post("/api/jobs", headers=headers, json={
        **payload, "skills": [{**skill, "weight": True}],
    }).status_code == 422
    job = browser.post("/api/jobs", headers=headers, json=payload).json()
    assert job["skills"][0]["display_name"] == "JavaScript"
    assert job["skills"][0]["requirement_type"] == "nice_to_have"
    updated = browser.patch(f"/api/jobs/{job['id']}", headers=headers, json={
        **payload, "skills": [{**skill, "weight": 3}], "expected_version": 1,
    }).json()
    assert updated["skills"][0]["id"] == job["skills"][0]["id"]
    assert updated["skills"][0]["weight"] == 3
    assert updated["skills"][0]["version"] == 2
    assert updated["requirements_revision"] == 2


def test_concurrent_skill_creation_returns_one_identity(client):
    browser, headers, database = client

    def create(_):
        with TestClient(create_app(database)) as other:
            other.post("/api/auth/login", json={"login_name": "hr", "password": "synthetic-hr-password"})
            token = {"X-XSRF-TOKEN": other.cookies["XSRF-TOKEN"]}
            return other.post("/api/skills", headers=token, json={"name": "ConcurrentSkill"}).json()["id"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert len(set(pool.map(create, range(2)))) == 1
    assert len(browser.get("/api/skills", params={"q": "ConcurrentSkill"}).json()) == 1


@pytest.mark.parametrize("query, expected", [
    ("RAG", {"Retrieval-Augmented Generation"}),
    ("LLM", {"Large Language Model"}),
    ("large language models", {"Large Language Model"}),
    ("BA", {"Business Analyst", "Business Analysis"}),
    ("QA", {"Quality Assurance"}),
    ("Retrieval Augmnted Generation", {"Retrieval-Augmented Generation"}),
])
def test_catalog_search_understands_aliases_and_long_typos(client, query, expected):
    browser, _, _ = client
    names = {skill["display_name"] for skill in browser.get("/api/skills", params={"q": query}).json()}
    assert expected <= names


def test_ai_suggestion_is_transient_validated_and_only_requested_for_unknown(client, monkeypatch):
    browser, headers, _ = client
    calls = []
    def suggest(term, system, code, message):
        calls.append(term)
        return {"name": "Synthetic Research Method", "aliases": ["SRM"], "category": "Business"}
    monkeypatch.setattr(matching, "request_json", suggest)
    assert browser.post("/api/skills/suggest", headers=headers, json={"term": "RAG"}).status_code == 409
    assert calls == []
    suggestion = browser.post("/api/skills/suggest", headers=headers, json={"term": "unknownxyz"}).json()
    assert calls == ["unknownxyz"]
    assert browser.get("/api/skills", params={"q": "Synthetic Research Method"}).json() == []
    added = browser.post("/api/skills", headers=headers, json={**suggestion, "aliases": ["SRM", "unknownxyz"]})
    assert added.status_code == 201
    assert browser.post("/api/skills", headers=headers, json={"name": "srm"}).json()["id"] == added.json()["id"]
    updated = browser.post("/api/skills", headers=headers, json={
        "name": "Synthetic Research Method", "aliases": ["SRM", "another-alias"], "category": "Business",
    })
    assert updated.status_code == 200
    assert browser.get("/api/skills", params={"q": "another-alias"}).json()[0]["id"] == added.json()["id"]
    assert browser.post("/api/skills", headers=headers, json={"name": "BA"}).status_code == 409
    monkeypatch.setattr(matching, "request_json", lambda *args: {"name": "Bad", "aliases": "wrong", "category": "AI"})
    assert browser.post("/api/skills/suggest", headers=headers, json={"term": "otherunknown"}).status_code == 502
    def fail(*args):
        raise matching.AnalysisError("SKILL_SUGGESTION_FAILED", "Unavailable.", 503)
    monkeypatch.setattr(matching, "request_json", fail)
    assert browser.post("/api/skills/suggest", headers=headers, json={"term": "otherunknown"}).status_code == 503


def test_confirmed_shared_abbreviation_returns_each_meaning(client):
    browser, headers, database = client
    response = browser.post("/api/skills", headers=headers, json={
        "name": "Quality Analyst", "aliases": ["QA"], "category": "Testing",
    })
    assert response.status_code == 201
    initialize(database)
    results = browser.get("/api/skills", params={"q": "QA"}).json()
    assert {item["display_name"] for item in results} >= {"Quality Analyst", "Quality Assurance"}
    assert all("QA" in item["ambiguous_aliases"] for item in results)


def old_database(path, duplicate=False):
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO jobs (id, title, min_experience_years, max_experience_years) VALUES ('job', 'Job', 0, 3)")
        db.execute(
            """INSERT INTO job_skills (id, job_id, display_name, normalized_name, weight, version)
               VALUES ('original', 'job', 'JS', 'js', 2, 4)"""
        )
        if duplicate:
            db.execute(
                """INSERT INTO job_skills (id, job_id, display_name, normalized_name)
                   VALUES ('second', 'job', 'JavaScript', 'javascript')"""
            )


def test_migration_preserves_existing_skill_and_is_idempotent(tmp_path):
    path = tmp_path / "old.db"
    old_database(path)
    initialize(path)
    initialize(path)
    with sqlite3.connect(path) as db:
        row = db.execute(
            """SELECT j.id, j.display_name, j.weight, j.version, j.requirement_type, c.display_name
               FROM job_skills j JOIN skill_catalog c ON c.id = j.catalog_skill_id"""
        ).fetchone()
        assert row == ("original", "JS", 2, 4, "must_have", "JavaScript")


def test_migration_rolls_back_alias_collisions(tmp_path):
    path = tmp_path / "old.db"
    old_database(path, duplicate=True)
    with pytest.raises(RuntimeError, match="duplicate skills or aliases"):
        initialize(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM job_skills").fetchone()[0] == 2
        assert db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'skill_catalog'"
        ).fetchone() is None
        assert "catalog_skill_id" not in {row[1] for row in db.execute("PRAGMA table_info(job_skills)")}


def test_migration_reports_existing_abbreviation_without_losing_job(tmp_path):
    path = tmp_path / "existing.db"
    old_database(path)
    initialize(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO skill_catalog (id, display_name, normalized_name) VALUES ('old-rag', 'RAG', 'rag')")
        db.execute("DELETE FROM skill_aliases WHERE normalized_alias = 'rag'")
    with pytest.raises(RuntimeError, match="conflict for RAG"):
        initialize(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT display_name FROM skill_catalog WHERE id = 'old-rag'").fetchone() == ("RAG",)
        assert db.execute("SELECT display_name FROM job_skills WHERE id = 'original'").fetchone() == ("JS",)
