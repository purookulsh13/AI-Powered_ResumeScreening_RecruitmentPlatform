import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from .models import SCHEMA
from .services.skills import migrate_skills

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

def database_path() -> Path:
    value = os.getenv("DATABASE_PATH", "backend/data/screening.db")
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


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


def change_application_status(connection: sqlite3.Connection, application_id: str,
                              status: str, expected_version: int, user_id: str) -> str:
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
        changed_at = datetime.now(timezone.utc).isoformat()
        connection.execute(
            """UPDATE applications SET status = ?, status_changed_by = ?, status_changed_at = ?,
               version = version + 1 WHERE id = ?""",
            (status, user_id, changed_at, application_id),
        )
        connection.execute(
            """INSERT INTO application_status_history
               (id, application_id, old_status, new_status, changed_by, changed_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), application_id, current["status"], status, user_id, changed_at),
        )
    return "updated"


def application_status_history(connection: sqlite3.Connection, application_id: str) -> list[dict]:
    return [dict(row) for row in connection.execute(
        """SELECT h.old_status, h.new_status, h.changed_by, h.changed_at,
                  u.login_name AS changed_by_login
           FROM application_status_history h JOIN users u ON u.id = h.changed_by
           WHERE h.application_id = ? ORDER BY h.rowid DESC""",
        (application_id,),
    )]
