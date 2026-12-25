import sqlite3

from fastapi import APIRouter, Depends, Request, Response

from ..schemas import Login
from ..core.security import new_session, password_hash
from .dependencies import get_db, require_user
from .errors import api_error

router = APIRouter(prefix="/api/auth")


@router.post("/login")
def login(payload: Login, response: Response, db: sqlite3.Connection = Depends(get_db)):
    user = db.execute("SELECT * FROM users WHERE login_name = ?", (payload.login_name.strip(),)).fetchone()
    if not user or not user["is_active"] or not password_hash.verify(payload.password, user["password_hash"]):
        raise api_error(401, "INVALID_CREDENTIALS", "Invalid credentials or inactive account.")
    session, xsrf = new_session(db, user["id"])
    response.set_cookie("session", session, httponly=True, samesite="strict", max_age=43200)
    response.set_cookie("XSRF-TOKEN", xsrf, httponly=False, samesite="strict", max_age=43200)
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True}


@router.post("/logout")
def logout(request: Request, response: Response, user=Depends(require_user), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM sessions WHERE id = ?", (request.cookies.get("session"),))
    db.commit()
    response.delete_cookie("session")
    response.delete_cookie("XSRF-TOKEN")
    return {"message": "Signed out."}


@router.get("/me")
def me(user=Depends(require_user)):
    return {"id": user["id"], "login_name": user["login_name"], "role": user["role"], "is_active": True}
