import sqlite3

from fastapi import APIRouter, Depends, Response

from ..schemas import SkillCreate
from ..services.skills import create_skill, normalize_skill, skill_response
from .dependencies import get_db, require_hr

router = APIRouter(prefix="/api/skills")


@router.get("")
def search_skills(q: str = "", user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    prefix = normalize_skill(q)
    matches = []
    for row in db.execute("SELECT * FROM skill_catalog ORDER BY normalized_name"):
        skill = skill_response(db, row)
        if row["normalized_name"].startswith(prefix) or any(
            normalize_skill(alias).startswith(prefix) for alias in skill["aliases"]
        ):
            matches.append(skill)
    return matches


@router.post("", status_code=201)
def add_skill(payload: SkillCreate, response: Response, user=Depends(require_hr),
              db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        skill, created = create_skill(db, payload.name)
        result = skill_response(db, skill)
    if not created:
        response.status_code = 200
    return result
