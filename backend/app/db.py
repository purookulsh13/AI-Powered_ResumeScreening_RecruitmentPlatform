import os
import sqlite3
from contextlib import closing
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
