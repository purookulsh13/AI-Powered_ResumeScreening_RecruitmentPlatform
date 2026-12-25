import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.db import initialize
from app.main import create_app
from app.models import SCHEMA
from app.seed_admin import seed_admin


@pytest.fixture
def client(tmp_path):
    database = tmp_path / "test.db"
    seed_admin(database, "admin", "synthetic-admin-password")
    with TestClient(create_app(database)) as browser:
        assert browser.get("/api/skills").status_code == 401
        browser.post("/api/auth/login", json={"login_name": "admin", "password": "synthetic-admin-password"})
        admin_headers = {"X-XSRF-TOKEN": browser.cookies["XSRF-TOKEN"]}
        assert browser.get("/api/skills").status_code == 403
        browser.post("/api/admin/hr-users", headers=admin_headers,
                     json={"login_name": "hr", "password": "synthetic-hr-password"})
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
