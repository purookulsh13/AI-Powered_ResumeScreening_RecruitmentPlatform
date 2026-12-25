import secrets
from datetime import datetime, timezone
from sqlite3 import Connection

from fastapi import Depends, Request

from ..db import connect
from .errors import api_error


def get_db(request: Request):
    connection = connect(request.app.state.database)
    try:
        yield connection
    finally:
        connection.close()


def require_user(request: Request, db: Connection = Depends(get_db)):
    session_id = request.cookies.get("session")
    user = db.execute(
        """SELECT users.id, users.login_name, users.role, users.is_active, sessions.xsrf_token
           FROM sessions JOIN users ON sessions.user_id = users.id
           WHERE sessions.id = ? AND sessions.expires_at > ?""",
        (session_id, datetime.now(timezone.utc).isoformat()),
    ).fetchone()
    if not user or not user["is_active"]:
        raise api_error(401, "UNAUTHENTICATED", "Please sign in.")
    if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
        token = request.headers.get("X-XSRF-TOKEN", "")
        if not secrets.compare_digest(token, user["xsrf_token"]):
            raise api_error(403, "INVALID_XSRF", "The request could not be verified. Reload and try again.")
    return user


def require_admin(user=Depends(require_user)):
    if user["role"] != "admin":
        raise api_error(403, "FORBIDDEN", "Administrator access is required.")
    return user


def require_hr(user=Depends(require_user)):
    if user["role"] != "hr":
        raise api_error(403, "FORBIDDEN", "HR access is required.")
    return user
