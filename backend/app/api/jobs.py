import json
import sqlite3
import uuid
from decimal import Decimal, localcontext
from fractions import Fraction

from fastapi import APIRouter, Depends, Response

from ..db import get_matches, record_audit, saved_job_ids, set_saved_job
from ..schemas import JobInput, JobUpdate, VersionInput
from .dependencies import get_db, require_hr
from .errors import api_error

router = APIRouter(prefix="/api/jobs")


def weight_text(weight: Fraction) -> str:
    with localcontext() as context:
        context.prec = max(len(str(abs(weight.numerator))), len(str(weight.denominator))) + 350
        return str(Decimal(weight.numerator) / Decimal(weight.denominator))


def get_job(db: sqlite3.Connection, job_id: str):
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise api_error(404, "NOT_FOUND", "Job not found.")
    job = dict(row)
    job["is_archived"] = bool(row["is_archived"])
    job["skills"] = [dict(skill) for skill in db.execute(
        """SELECT id, catalog_skill_id, display_name, requirement_type, weight, version
           FROM job_skills WHERE job_id = ? ORDER BY rowid""", (job_id,)
    )]
    return job


def resolve_skills(db: sqlite3.Connection, skills):
    resolved = []
    for skill in skills:
        row = db.execute(
            "SELECT id, display_name FROM skill_catalog WHERE id = ?", (skill.catalog_skill_id,)
        ).fetchone()
        if not row:
            raise api_error(422, "VALIDATION_ERROR", "Select an existing catalog skill.")
        resolved.append((row, skill))
    return resolved


@router.get("")
def list_jobs(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    ids = db.execute("SELECT id FROM jobs ORDER BY created_at DESC, rowid DESC").fetchall()
    return [get_job(db, row["id"]) for row in ids]


@router.get("/saved")
def list_saved_jobs(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    return [get_job(db, job_id) for job_id in saved_job_ids(db, user["id"])]


@router.get("/{job_id}/review-order")
def review_order(job_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN")
        job = get_job(db, job_id)
        weights = {skill["id"]: Fraction(Decimal(str(skill["weight"]))) for skill in job["skills"]}
        total = sum(weights.values(), Fraction())
        applications = db.execute(
            """SELECT a.id, r.extracted_text, f.corrected_values, e.data_json
               FROM applications a
               LEFT JOIN resumes r ON r.application_id = a.id
               LEFT JOIN field_corrections f ON f.application_id = a.id
               LEFT JOIN extraction_results e ON e.id = (
                   SELECT id FROM extraction_results WHERE resume_id = r.id ORDER BY rowid DESC LIMIT 1
               )
               WHERE a.job_id = ? ORDER BY a.created_at, a.rowid""",
            (job_id,),
        ).fetchall()
        scored = []
        needs_review = []
        for application in applications:
            original = json.loads(application["data_json"] or "{}")
            corrections = json.loads(application["corrected_values"] or "{}")
            name = ({**original, **corrections}.get("name") or "").strip() or "Unnamed candidate"
            entry = {"application_id": application["id"], "display_name": name}
            if not (application["extracted_text"] or "").strip():
                needs_review.append({**entry, "reason": "No readable resume text."})
                continue
            if not total or application["corrected_values"] is None:
                needs_review.append({**entry, "reason": "Skill results are missing."})
                continue
            matches = get_matches(db, application["id"])
            by_skill = {match["job_skill_id"]: match for match in matches}
            if any(skill_id not in by_skill for skill_id in weights):
                needs_review.append({**entry, "reason": "Skill results are missing."})
                continue
            current = [by_skill[skill_id] for skill_id in weights]
            if any(match["freshness"] != "Current" for match in current):
                needs_review.append({**entry, "reason": "Skill results are outdated."})
                continue
            if any(
                match["verification"] == "unverified"
                or match["status"] not in ("matched", "not_found")
                or (match["status"] == "matched"
                    and (match["verification"] != "verified" or not match["source_line"]))
                for match in current
            ):
                needs_review.append({**entry, "reason": "Skill results require HR verification."})
                continue
            matched = sum((weights[match["job_skill_id"]] for match in current
                           if match["status"] == "matched"), Fraction())
            score = matched / total
            scored.append((score, {
                **entry, "matched_weight": weight_text(matched), "total_weight": weight_text(total),
                "percentage": round(float(score * 100), 2),
            }))
        scored.sort(key=lambda item: item[0], reverse=True)
        ordered = []
        for index, (score, entry) in enumerate(scored):
            tied = (index > 0 and scored[index - 1][0] == score) or (
                index + 1 < len(scored) and scored[index + 1][0] == score
            )
            rank = ordered[-1]["rank"] if index and scored[index - 1][0] == score else index + 1
            ordered.append({**entry, "rank": rank, "tied": tied})
    return {
        "formula": "Verified matched skill weights / all job skill weights × 100",
        "ordered": ordered, "needs_review": needs_review,
    }


@router.put("/{job_id}/saved", status_code=204)
def save_job(job_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    if not set_saved_job(db, user["id"], job_id, True):
        raise api_error(404, "NOT_FOUND", "Job not found.")
    return Response(status_code=204)


@router.delete("/{job_id}/saved", status_code=204)
def unsave_job(job_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    if not set_saved_job(db, user["id"], job_id, False):
        raise api_error(404, "NOT_FOUND", "Job not found.")
    return Response(status_code=204)


@router.post("", status_code=201)
def create_job(payload: JobInput, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    job_id = str(uuid.uuid4())
    with db:
        db.execute("BEGIN IMMEDIATE")
        skills = resolve_skills(db, payload.skills)
        db.execute(
            """INSERT INTO jobs (id, title, min_experience_years, max_experience_years, created_by, vacancies)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (job_id, payload.title, payload.min_experience_years, payload.max_experience_years,
             user["id"], payload.vacancies),
        )
        db.executemany(
            """INSERT INTO job_skills
               (id, job_id, catalog_skill_id, display_name, normalized_name, requirement_type, weight)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(str(uuid.uuid4()), job_id, row["id"], row["display_name"], row["display_name"].casefold(),
              skill.requirement_type, skill.weight) for row, skill in skills],
        )
        fields = ["title", "requirements"]
        if payload.vacancies is not None:
            fields.append("vacancies")
        record_audit(db, user["id"], "JOB_CREATED", job_id, {"fields": fields})
    return get_job(db, job_id)


@router.patch("/{job_id}")
def edit_job(job_id: str, payload: JobUpdate, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = get_job(db, job_id)
        if job["version"] != payload.expected_version:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        vacancies = payload.vacancies if "vacancies" in payload.model_fields_set else job["vacancies"]
        skills = resolve_skills(db, payload.skills)
        old_skills = {s["catalog_skill_id"]: s for s in job["skills"]}
        new_skills = {row["id"]: (row, skill) for row, skill in skills}
        changed = (
            [(s["catalog_skill_id"], s["requirement_type"], s["weight"]) for s in job["skills"]]
            != [(row["id"], skill.requirement_type, skill.weight) for row, skill in skills]
            or job["min_experience_years"] != payload.min_experience_years
            or job["max_experience_years"] != payload.max_experience_years
        )
        db.execute(
            """UPDATE jobs SET title = ?, min_experience_years = ?, max_experience_years = ?, vacancies = ?,
               requirements_revision = requirements_revision + ?, version = version + 1,
               updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (payload.title, payload.min_experience_years, payload.max_experience_years, vacancies, int(changed), job_id),
        )
        for catalog_id, old in old_skills.items():
            if catalog_id not in new_skills:
                db.execute("DELETE FROM job_skills WHERE id = ?", (old["id"],))
            else:
                _, skill = new_skills[catalog_id]
                if old["requirement_type"] != skill.requirement_type or old["weight"] != skill.weight:
                    db.execute(
                        """UPDATE job_skills SET requirement_type = ?, weight = ?, version = version + 1
                           WHERE id = ?""",
                        (skill.requirement_type, skill.weight, old["id"]),
                    )
        for catalog_id, (row, skill) in new_skills.items():
            if catalog_id not in old_skills:
                db.execute(
                    """INSERT INTO job_skills
                       (id, job_id, catalog_skill_id, display_name, normalized_name, requirement_type, weight)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), job_id, catalog_id, row["display_name"],
                     row["display_name"].casefold(), skill.requirement_type, skill.weight),
                )
        fields = []
        if job["title"] != payload.title:
            fields.append("title")
        if changed:
            fields.append("requirements")
        if job["vacancies"] != vacancies:
            fields.append("vacancies")
        record_audit(db, user["id"], "JOB_UPDATED", job_id, {"fields": fields})
    return get_job(db, job_id)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: str, payload: VersionInput, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = get_job(db, job_id)
        if job["version"] != payload.expected_version:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        if db.execute("SELECT 1 FROM applications WHERE job_id = ?", (job_id,)).fetchone():
            raise api_error(409, "JOB_HAS_APPLICATIONS", "This job has applications and cannot be deleted.")
        db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        record_audit(db, user["id"], "JOB_DELETED", job_id)
    return Response(status_code=204)
