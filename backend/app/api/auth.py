import sqlite3

from fastapi import APIRouter, Depends, Request, Response

from ..schemas import Login
from ..core.security import SESSION_SECONDS, new_session
from ..db import authenticate_login, platform_settings, record_audit
from .dependencies import get_db, require_user
from .errors import api_error

router = APIRouter(prefix="/api/auth")


@router.post("/login")
def login(payload: Login, response: Response, db: sqlite3.Connection = Depends(get_db)):
    status, user = authenticate_login(db, payload.login_name.strip(), payload.password)
    if status == "blocked":
        raise api_error(429, "LOGIN_BACKOFF", "Too many sign-in attempts. Try again later.")
    if user is None:
        raise api_error(401, "INVALID_CREDENTIALS", "Invalid credentials or inactive account.")
    with db:
        session, xsrf = new_session(db, user["id"])
        record_audit(db, user["id"], "LOGIN_SUCCESS", user["id"])
        default_theme = platform_settings(db)["default_theme"]
    response.set_cookie("session", session, httponly=True, samesite="strict", max_age=SESSION_SECONDS)
    response.set_cookie("XSRF-TOKEN", xsrf, httponly=False, samesite="strict", max_age=SESSION_SECONDS)
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True,
            "default_theme": default_theme}


@router.post("/logout")
def logout(request: Request, response: Response, user=Depends(require_user), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM sessions WHERE id = ?", (request.cookies.get("session"),))
    db.commit()
    response.delete_cookie("session")
    response.delete_cookie("XSRF-TOKEN")
    return {"message": "Signed out."}


@router.get("/me")
def me(user=Depends(require_user), db: sqlite3.Connection = Depends(get_db)):
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True,
            "default_theme": platform_settings(db)["default_theme"]}
