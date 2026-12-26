import json
import sqlite3

from ..api.errors import api_error
from ..db import application_status_history, get_matches, get_summary


def experience_label(years: float | None, minimum: float, maximum: float) -> str:
    if years is None:
        return "Not stated / not comparable"
    if years < minimum:
        return "Below range"
    if years > maximum:
        return "Above range"
    return "Within range"


def candidate_reference(db: sqlite3.Connection, candidate_id: str) -> dict:
    row = db.execute(
        """SELECT e.data_json, c.corrected_values FROM applications a
           LEFT JOIN resumes r ON r.application_id = a.id
           LEFT JOIN extraction_results e ON e.id = (
               SELECT id FROM extraction_results WHERE resume_id = r.id ORDER BY rowid DESC LIMIT 1
           )
           LEFT JOIN field_corrections c ON c.application_id = a.id
           WHERE a.candidate_id = ? ORDER BY a.rowid DESC LIMIT 1""",
        (candidate_id,),
    ).fetchone()
    extracted = json.loads(row["data_json"] or "{}") if row else {}
    corrections = json.loads(row["corrected_values"] or "{}") if row else {}
    return {"id": candidate_id, "display_name": corrections.get("name") or extracted.get("name") or "Unnamed candidate"}


def get_profile(db: sqlite3.Connection, application_id: str) -> dict:
    row = db.execute(
        """SELECT a.id, a.candidate_id, a.job_id, a.status, a.version,
                  j.title AS job_title, j.min_experience_years, j.max_experience_years,
                  c.email_display, c.version AS candidate_version,
                  r.id AS resume_id, r.processing_state, r.extracted_text,
                  f.corrected_values, f.version AS correction_version
           FROM applications a JOIN candidates c ON c.id = a.candidate_id
           JOIN jobs j ON j.id = a.job_id JOIN resumes r ON r.application_id = a.id
           JOIN field_corrections f ON f.application_id = a.id WHERE a.id = ?""",
        (application_id,),
    ).fetchone()
    if not row:
        raise api_error(404, "NOT_FOUND", "Application not found.")
    attempt = db.execute(
        "SELECT * FROM extraction_results WHERE resume_id = ? ORDER BY rowid DESC LIMIT 1",
        (row["resume_id"],),
    ).fetchone()
    original = json.loads(attempt["data_json"]) if attempt and attempt["data_json"] else {}
    verification = json.loads(attempt["verification_json"]) if attempt and attempt["verification_json"] else {}
    corrections = json.loads(row["corrected_values"])
    effective = {**original, **corrections}
    effective["email"] = row["email_display"]
    missing = []
    if not (effective.get("name") or "").strip():
        missing.append("name")
    if not (effective.get("email") or "").strip() and not (effective.get("phone") or "").strip():
        missing.append("email or phone")
    if not any(skill.strip() for skill in effective.get("skills") or []):
        missing.append("at least one skill")
    matches = get_matches(db, application_id)
    must_haves = [
        skill["id"] for skill in db.execute(
            "SELECT id FROM job_skills WHERE job_id = ? AND requirement_type = 'must_have'",
            (row["job_id"],),
        )
    ]
    by_skill = {match["job_skill_id"]: match for match in matches}
    required_matches = [by_skill.get(skill_id) for skill_id in must_haves]
    if not must_haves or any(
        match is None or match["freshness"] != "Current"
        or match["status"] not in ("matched", "not_found")
        or (match["status"] == "matched"
            and (match["verification"] != "verified" or not match["source_line"]))
        for match in required_matches
    ):
        must_have_result = "Cannot verify"
    elif any(match is not None and match["status"] == "not_found" for match in required_matches):
        must_have_result = "Some must-haves missing"
    else:
        must_have_result = "All must-haves found"
    return {
        "id": row["id"], "candidate_id": row["candidate_id"], "job_id": row["job_id"],
        "job_title": row["job_title"], "status": row["status"], "version": row["version"],
        "candidate_version": row["candidate_version"], "correction_version": row["correction_version"],
        "processing_state": row["processing_state"],
        "failure_code": attempt["failure_code"] if attempt else None,
        "original": original, "verification": verification, "corrections": corrections,
        "effective": effective, "missing": missing, "has_readable_text": bool(row["extracted_text"].strip()),
        "status_history": application_status_history(db, application_id),
        "matches": matches, "must_have_result": must_have_result,
        "must_have_detail": "No must-haves specified." if not must_haves else None,
        "summary": get_summary(db, application_id),
        "experience": {
            "label": experience_label(effective.get("total_experience_years"),
                                      row["min_experience_years"], row["max_experience_years"]),
            "source_line": None if "total_experience_years" in corrections else
                verification.get("experience", {}).get("source_line"),
        },
    }
