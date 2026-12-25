import secrets
from datetime import datetime, timedelta, timezone
from sqlite3 import Connection

from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()


def new_session(db: Connection, user_id: str) -> tuple[str, str]:
    session = secrets.token_urlsafe(32)
    xsrf = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    db.execute(
        "INSERT INTO sessions (id, user_id, xsrf_token, expires_at) VALUES (?, ?, ?, ?)",
        (session, user_id, xsrf, expires),
    )
    db.commit()
    return session, xsrf
