import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.core.security import password_hash
from app.seed_admin import seed_admin


def test_spa_fallback_keeps_api_404(tmp_path, monkeypatch):
    static = tmp_path / "frontend"
    static.mkdir()
    (static / "index.html").write_text("<h1>Synthetic application</h1>", encoding="utf-8")
    (static / "app.js").write_text("console.log('synthetic');", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("not a public asset", encoding="utf-8")
    monkeypatch.setattr(main, "FRONTEND_DIR", static)
    with TestClient(main.create_app(tmp_path / "test.db")) as client:
        assert client.get("/api/health").status_code == 200
        assert "Synthetic application" in client.get("/users/profile").text
        assert "console.log" in client.get("/app.js").text
        for path in ("/api", "/api/does-not-exist", "/api/does-not-exist/deeper"):
            assert client.get(path).status_code == 404
            assert client.post(path).status_code == 404
        assert client.get("/%2e%2e/outside.txt").status_code == 404


def test_spa_missing_build_is_not_success(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "FRONTEND_DIR", tmp_path / "missing")
    with TestClient(main.create_app(tmp_path / "test.db")) as client:
        assert client.get("/").status_code == 404


def test_secure_cookies_only_in_production(tmp_path, monkeypatch):
    database = tmp_path / "test.db"
    seed_admin(database, "admin", "synthetic-admin-password")
    for environment, secure in (("development", False), ("production", True)):
        monkeypatch.setenv("APP_ENV", environment)
        with TestClient(main.create_app(database), base_url="https://testserver") as client:
            response = client.post("/api/auth/login", json={
                "login_name": "admin", "password": "synthetic-admin-password",
            })
            assert response.status_code == 200
            cookies = response.headers.get_list("set-cookie")
            assert len(cookies) == 2
            assert all(("secure" in cookie.lower()) == secure for cookie in cookies)
            response = client.post("/api/auth/logout", headers={"X-XSRF-TOKEN": client.cookies["XSRF-TOKEN"]})
            assert response.status_code == 200
            assert all(("secure" in cookie.lower()) == secure for cookie in response.headers.get_list("set-cookie"))


def test_seed_admin_command_is_idempotent_and_requires_credentials(tmp_path):
    database = tmp_path / "test.db"
    env = os.environ.copy()
    env.update({"DATABASE_PATH": str(database), "ADMIN_LOGIN": "admin",
                "ADMIN_PASSWORD": "synthetic-admin-password"})
    backend = Path(__file__).resolve().parents[1]
    for _ in range(2):
        result = subprocess.run([sys.executable, "-m", "app.seed_admin"], cwd=backend, env=env,
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == 0
        assert env["ADMIN_PASSWORD"] not in result.stdout + result.stderr
    with sqlite3.connect(database) as db:
        rows = db.execute("SELECT login_name, password_hash FROM users WHERE role = 'admin'").fetchall()
    assert len(rows) == 1 and rows[0][0] == "admin"
    assert password_hash.verify(env["ADMIN_PASSWORD"], rows[0][1])
    env["DATABASE_PATH"] = str(tmp_path / "missing.db")
    env["ADMIN_PASSWORD"] = ""
    result = subprocess.run([sys.executable, "-m", "app.seed_admin"], cwd=backend, env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode != 0


def test_trusted_proxy_chain_ignores_spoofed_prefix_and_limits_per_client(tmp_path, monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "198.51.100.10/32, 192.0.2.0/24")
    app = main.create_app(tmp_path / "test.db")
    with TestClient(app, client=("198.51.100.10", 1234)) as client:
        for number in range(5):
            headers = {"X-Forwarded-For": f"203.0.113.{number + 10}, 203.0.113.1, 192.0.2.10"}
            assert client.post("/api/access-requests", headers=headers, content="bad json").status_code == 422
        headers = {"X-Forwarded-For": "203.0.113.99, 203.0.113.1, 192.0.2.10"}
        assert client.post("/api/access-requests", headers=headers, content="bad json").status_code == 429
        headers = {"X-Forwarded-For": "203.0.113.2, 192.0.2.10"}
        assert client.post("/api/access-requests", headers=headers, content="bad json").status_code == 422
        for headers in ({"X-Forwarded-For": "192.0.2.10"},
                        {"X-Forwarded-For": "not-an-address, 192.0.2.10"},
                        {"Forwarded": "for=203.0.113.1"}):
            assert client.post("/api/access-requests", headers=headers).status_code == 503


def test_untrusted_or_unconfigured_proxy_headers_fail_closed(tmp_path, monkeypatch):
    monkeypatch.delenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", raising=False)
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "198.51.100.10/32")
    app = main.create_app(tmp_path / "test.db")
    with TestClient(app, client=("198.51.100.11", 1234)) as client:
        assert client.post("/api/access-requests", headers={"X-Forwarded-For": "203.0.113.1"}).status_code == 503
    monkeypatch.delenv("TRUSTED_PROXY_CIDRS")
    with TestClient(main.create_app(tmp_path / "unconfigured.db"),
                    client=("198.51.100.10", 1234)) as client:
        assert client.post("/api/access-requests", headers={"X-Forwarded-For": "203.0.113.1"}).status_code == 503
    monkeypatch.setenv("APP_ENV", "production")
    with TestClient(main.create_app(tmp_path / "production.db"),
                    client=("198.51.100.10", 1234)) as client:
        assert client.post("/api/access-requests").status_code == 503


def test_opt_in_demo_limit_is_shared_and_does_not_trust_forwarded_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", "true")
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "example.test")
    monkeypatch.delenv("TRUSTED_PROXY_CIDRS", raising=False)
    app = main.create_app(tmp_path / "demo.db")
    with TestClient(app, client=("198.51.100.10", 1234)) as first:
        config = first.get("/api/access-request-config")
        assert config.json() == {"shared_demo_limit": True}
        assert config.headers["cache-control"] == "no-store"
        payload = {
            "full_name": "Synthetic Person", "work_email": "person@example.test",
            "phone": "+1 555 010 1234", "employee_id": "EMP-1",
            "department": "Recruitment", "designation": "HR",
            "manager_name": "Synthetic Manager", "manager_email": "manager@example.test",
            "password": "synthetic-password", "password_confirmation": "synthetic-password",
        }
        assert first.post("/api/access-requests", json=payload,
                          headers={"X-Forwarded-For": "203.0.113.1"}).status_code == 202
        for number in range(2):
            assert first.post("/api/access-requests", content="bad json",
                              headers={"X-Forwarded-For": f"203.0.113.{number + 2}"}).status_code == 422
    with TestClient(app, client=("198.51.100.11", 5678)) as second:
        for _ in range(2):
            assert second.post("/api/access-requests", content="bad json",
                               headers={"Forwarded": "for=203.0.113.20"}).status_code == 422
        assert second.post("/api/access-requests", content="bad json",
                           headers={"X-Forwarded-For": "203.0.113.30"}).status_code == 429
        with sqlite3.connect(tmp_path / "demo.db") as db:
            db.execute("UPDATE access_request_attempts SET attempted_at = 0")
        assert second.post("/api/access-requests", content="bad json").status_code == 422


def test_demo_mode_fails_closed_when_limit_storage_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", "true")
    monkeypatch.delenv("TRUSTED_PROXY_CIDRS", raising=False)

    def fail_limit(*_args):
        raise sqlite3.OperationalError("synthetic failure")

    monkeypatch.setattr(main, "record_access_request_attempt", fail_limit)
    with TestClient(main.create_app(tmp_path / "failure.db")) as client:
        assert client.post("/api/access-requests").status_code == 503


@pytest.mark.parametrize("setting", [None, "false"])
def test_demo_mode_defaults_off_and_rejects_invalid_setting(tmp_path, monkeypatch, setting):
    if setting is None:
        monkeypatch.delenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", raising=False)
    else:
        monkeypatch.setenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", setting)
    with TestClient(main.create_app(tmp_path / "default.db")) as client:
        assert client.get("/api/access-request-config").json() == {"shared_demo_limit": False}
    monkeypatch.setenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", "yes")
    with pytest.raises(ValueError, match="DEMO_SHARED_ACCESS_REQUEST_LIMIT"):
        main.create_app()


@pytest.mark.parametrize("value", ["not-a-network", "0.0.0.0/0", "::/0"])
def test_invalid_or_universal_proxy_trust_is_rejected(monkeypatch, value):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", value)
    with pytest.raises(ValueError):
        main.create_app()
