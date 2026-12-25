import os
import uuid
from contextlib import closing
from pathlib import Path

from .db import connect, database_path, initialize
from .core.security import password_hash


def seed_admin(path: Path, login_name: str, password: str) -> bool:
    if not login_name.strip() or not password:
        raise ValueError("Set ADMIN_LOGIN and ADMIN_PASSWORD before seeding.")
    initialize(path)
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
            return False
        db.execute(
            "INSERT INTO users (id, login_name, password_hash, role) VALUES (?, ?, ?, 'admin')",
            (str(uuid.uuid4()), login_name.strip(), password_hash.hash(password)),
        )
    return True


if __name__ == "__main__":
    created = seed_admin(database_path(), os.getenv("ADMIN_LOGIN", ""), os.getenv("ADMIN_PASSWORD", ""))
    print("Administrator created." if created else "An administrator already exists; no changes made.")
