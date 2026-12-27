import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse

from ..db import (ROOT, acquire_analysis_lock, application_ids, change_application_status, dashboard_data, filter_skills,
                  job_archive_state, matching_input, record_application_review, record_audit, recruitment_analytics, release_analysis_lock,
                  save_matches, save_summary, summary_snapshot)
from ..schemas import ApplicationStatus, DetailsUpdate, ExperienceLabel, ReviewInput, StatusUpdate
from ..services import extraction, matching, summary
from ..services.evidence import catalog_skill_evidence
from ..services.pdf_processing import MAX_PDF_BYTES, read_pdf
from ..services.profile import candidate_reference, get_profile
from .dependencies import get_db, require_hr
from .errors import api_error

router = APIRouter(prefix="/api")


@router.get("/dashboard")
def dashboard(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    return dashboard_data(db, user["id"])


@router.get("/me/recruitment-analytics")
def personal_analytics(user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    return recruitment_analytics(db, user["id"])


@contextmanager
def analysis_lock(db: sqlite3.Connection, application_id: str):
    get_profile(db, application_id)
    owner_token = str(uuid.uuid4())
    if not acquire_analysis_lock(db, application_id, owner_token):
        raise api_error(409, "ANALYSIS_IN_PROGRESS", "Analysis is already in progress.")
    try:
        yield owner_token
    finally:
        release_analysis_lock(db, application_id, owner_token)


def email_conflict(db: sqlite3.Connection, candidate_id: str, message: str, code: str) -> HTTPException:
    return HTTPException(status_code=409, detail={
        "code": code, "message": message, "existing_candidate": candidate_reference(db, candidate_id),
    })


def verified_email(result, verification) -> str | None:
    if result and result.email and verification and verification["email"]["state"] == "verified":
        return result.email.strip() or None
    return None


def save_attempt(db, resume_id, result, verification, state, failure_code=None):
    db.execute(
        """INSERT INTO extraction_results
           (id, resume_id, data_json, verification_json, processing_state, failure_code)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (str(uuid.uuid4()), resume_id, result.model_dump_json() if result else None,
         json.dumps(verification) if verification else None, state,
         failure_code or (None if state == "COMPLETED" else state)),
    )


@router.post("/jobs/{job_id}/applications", status_code=201)
def upload_application(job_id: str, file: UploadFile = File(...),
                       user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    archived = job_archive_state(db, job_id)
    if archived is None:
        raise api_error(404, "NOT_FOUND", "Job not found.")
    if archived:
        raise api_error(409, "JOB_ARCHIVED", "This job is archived and cannot accept new resumes.")
    if not file.filename or not file.filename.lower().endswith(".pdf") or file.content_type != "application/pdf":
        raise api_error(415, "INVALID_PDF", "Choose a PDF file.")
    data = file.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise api_error(413, "FILE_TOO_LARGE", "The PDF must be no larger than 20 MB.")
    text = read_pdf(data)
    result, verification, state = extraction.extract(text)
    email = verified_email(result, verification)
    application_id, resume_id = str(uuid.uuid4()), str(uuid.uuid4())
    directory = Path(os.getenv("RESUME_STORAGE_PATH", "backend/data/resumes"))
    if not directory.is_absolute():
        directory = ROOT / directory
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{resume_id}.pdf"
    saved = False
    committed = False
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            archived = job_archive_state(db, job_id)
            if archived is None:
                raise api_error(404, "NOT_FOUND", "Job not found.")
            if archived:
                raise api_error(409, "JOB_ARCHIVED", "This job is archived and cannot accept new resumes.")
            candidate = db.execute(
                "SELECT id FROM candidates WHERE email_normalized = ?", (email.casefold(),)
            ).fetchone() if email else None
            if candidate:
                candidate_id = candidate["id"]
                if db.execute("SELECT 1 FROM applications WHERE candidate_id = ? AND job_id = ?",
                              (candidate_id, job_id)).fetchone():
                    raise email_conflict(db, candidate_id, "This candidate already has an application for this job. No upload was saved.", "DUPLICATE_APPLICATION")
                if db.execute("SELECT 1 FROM applications WHERE candidate_id = ? AND status NOT IN ('Hired', 'Not Proceeding')",
                              (candidate_id,)).fetchone():
                    raise email_conflict(db, candidate_id, "This candidate has an open application. No upload was saved.", "ACTIVE_APPLICATION")
            else:
                candidate_id = str(uuid.uuid4())
                db.execute("INSERT INTO candidates (id, email_display, email_normalized) VALUES (?, ?, ?)",
                           (candidate_id, email, email.casefold() if email else None))
            with path.open("xb") as output:
                saved = True
                output.write(data)
            db.execute("INSERT INTO applications (id, candidate_id, job_id, uploaded_by) VALUES (?, ?, ?, ?)",
                       (application_id, candidate_id, job_id, user["id"]))
            db.execute(
                """INSERT INTO resumes (id, application_id, private_file_path, byte_size, content_type, processing_state, extracted_text)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (resume_id, application_id, str(path), len(data), "application/pdf", state, text),
            )
            db.execute("INSERT INTO field_corrections (application_id) VALUES (?)", (application_id,))
            save_attempt(db, resume_id, result, verification, state)
            record_audit(db, user["id"], "RESUME_UPLOADED", application_id)
        committed = True
    finally:
        if saved and not committed:
            path.unlink(missing_ok=True)
    if not text.strip():
        profile = get_profile(db, application_id)
        profile["automatic_matching"] = {"state": "cannot_verify"}
        return profile
    try:
        profile = run_matching(application_id, user, db)
    except HTTPException as exc:
        if exc.status_code not in (409, 502, 503):
            raise
        profile = get_profile(db, application_id)
        profile["automatic_matching"] = {"state": "failed", "error": exc.detail}
    else:
        profile["automatic_matching"] = {"state": "completed"}
    return profile


@router.get("/applications")
def list_applications(job_id: str | None = None, status: ApplicationStatus | None = None,
                      experience: ExperienceLabel | None = None, skill_id: list[str] = Query(default=[]),
                      user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    selected = filter_skills(db, skill_id)
    if selected is None:
        raise api_error(422, "VALIDATION_ERROR", "Select existing skills from the catalog.")
    results = []
    for application_id in application_ids(db, job_id, status):
        profile = get_profile(db, application_id)
        if experience and profile["experience"]["label"] != experience:
            continue
        evidence = []
        if selected:
            row = db.execute("SELECT extracted_text FROM resumes WHERE application_id = ?", (application_id,)).fetchone()
            text = row["extracted_text"] if row else ""
            for skill in selected:
                line, state = catalog_skill_evidence(
                    text, skill["name"], skill["aliases"], skill["ambiguous_aliases"],
                )
                if line:
                    evidence.append({"name": skill["name"], "source_line": line, "verification": state})
        matched = [item["name"] for item in evidence]
        if selected and not matched:
            continue
        profile["filter_skill_matches"] = matched
        profile["filter_skill_evidence"] = evidence
        results.append(profile)
    return results


@router.get("/applications/{application_id}")
def get_application(application_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    return get_profile(db, application_id)


@router.post("/applications/{application_id}/review", status_code=204)
def record_review(application_id: str, payload: ReviewInput | None = None,
                  user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    get_profile(db, application_id)
    if not record_application_review(db, application_id, user["id"]):
        raise api_error(404, "NOT_FOUND", "Application not found.")
    return Response(status_code=204)


@router.get("/applications/{application_id}/resume")
def get_resume(application_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT private_file_path FROM resumes WHERE application_id = ?", (application_id,)).fetchone()
    if not row:
        raise api_error(404, "NOT_FOUND", "Resume not found.")
    if not Path(row["private_file_path"]).is_file():
        raise api_error(404, "RESUME_MISSING", "The stored resume file could not be found.")
    return FileResponse(row["private_file_path"], media_type="application/pdf", filename="resume.pdf")


@router.patch("/applications/{application_id}/status")
def update_status(application_id: str, payload: StatusUpdate, user=Depends(require_hr),
                  db: sqlite3.Connection = Depends(get_db)):
    result = change_application_status(db, application_id, payload.status, payload.expected_version, user["id"],
                                       payload.confirmed, payload.reason)
    if result == "not_found":
        raise api_error(404, "NOT_FOUND", "Application not found.")
    if result == "stale":
        raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
    if result == "confirmation_required":
        raise api_error(422, "VALIDATION_ERROR", "Confirm the Not Proceeding status change.")
    if result == "reason_required":
        raise api_error(422, "VALIDATION_ERROR", "Enter a reason for Not Proceeding.")
    return get_profile(db, application_id)


@router.post("/applications/{application_id}/matching")
def run_matching(application_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with analysis_lock(db, application_id) as owner:
        with db:
            db.execute("BEGIN")
            inputs, skills, snapshot = matching_input(db, application_id)
        try:
            results = matching.compare(skills, inputs["extracted_text"])
        except matching.AnalysisError as exc:
            raise api_error(exc.status, exc.code, exc.message) from exc
        outcome = save_matches(db, application_id, snapshot, inputs["requirements_revision"], results, owner)
        if outcome == "expired":
            raise api_error(409, "ANALYSIS_EXPIRED", "Analysis timed out. Run matching again.")
        return get_profile(db, application_id)


@router.post("/applications/{application_id}/summary")
def generate_summary(application_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    with analysis_lock(db, application_id) as owner:
        with db:
            db.execute("BEGIN")
            profile = get_profile(db, application_id)
            if profile["missing"]:
                raise api_error(409, "INCOMPLETE_PROFILE", "Complete the candidate details before generating a summary.")
            if not profile["matches"]:
                raise api_error(409, "MATCHING_REQUIRED", "Run skill comparison before generating a summary.")
            if any(item["freshness"] != "Current" for item in profile["matches"]):
                raise api_error(409, "MATCHING_OUTDATED", "Skill comparison is outdated. Run it again first.")
            inputs, _, _ = matching_input(db, application_id)
            snapshot = summary_snapshot(db, application_id)
        summary_text, evidence = summary.generate(profile)
        outcome = save_summary(db, application_id, snapshot, inputs["requirements_revision"], summary_text, evidence, owner)
        if outcome == "expired":
            raise api_error(409, "ANALYSIS_EXPIRED", "Analysis timed out. Generate the summary again.")
        return get_profile(db, application_id)


@router.patch("/applications/{application_id}/details")
def update_details(application_id: str, payload: DetailsUpdate, user=Depends(require_hr),
                   db: sqlite3.Connection = Depends(get_db)):
    supplied = payload.model_dump(exclude_unset=True, exclude={"expected_version", "candidate_expected_version"})
    for field in ("name", "email", "phone"):
        if isinstance(supplied.get(field), str):
            supplied[field] = supplied[field].strip() or None
    if supplied.get("email"):
        email = supplied["email"]
        if email.count("@") != 1 or any(character.isspace() for character in email) or not all(email.split("@")):
            raise api_error(422, "VALIDATION_ERROR", "Enter a valid email address.")
    if supplied.get("skills") is not None and "skills" in supplied:
        supplied["skills"] = [skill.strip() for skill in supplied["skills"] if skill.strip()]
    with db:
        db.execute("BEGIN IMMEDIATE")
        profile = get_profile(db, application_id)
        if profile["correction_version"] != payload.expected_version or (
            "email" in supplied and profile["candidate_version"] != payload.candidate_expected_version
        ):
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        if "email" in supplied:
            email = supplied["email"]
            normalized = email.casefold() if email else None
            candidate = db.execute("SELECT id FROM candidates WHERE email_normalized = ? AND id != ?",
                                   (normalized, profile["candidate_id"])).fetchone() if normalized else None
            if candidate:
                raise email_conflict(db, candidate["id"], "This email belongs to an existing candidate. No changes were saved.", "EMAIL_ALREADY_IN_USE")
            current = db.execute("SELECT email_display FROM candidates WHERE id = ?", (profile["candidate_id"],)).fetchone()
            if current["email_display"] != email:
                db.execute("UPDATE candidates SET email_display = ?, email_normalized = ?, version = version + 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                           (email, normalized, profile["candidate_id"]))
            db.execute(
                "UPDATE resumes SET processing_state = 'COMPLETED' WHERE application_id = ? AND processing_state = 'EMAIL_CONFLICT'",
                (application_id,),
            )
        corrections = {**profile["corrections"], **supplied}
        db.execute(
            """UPDATE field_corrections SET corrected_values = ?, version = version + 1,
               editor_id = ?, edited_at = CURRENT_TIMESTAMP WHERE application_id = ?""",
            (json.dumps(corrections), user["id"], application_id),
        )
    return get_profile(db, application_id)


@router.post("/applications/{application_id}/extraction/retry")
def retry_extraction(application_id: str, user=Depends(require_hr), db: sqlite3.Connection = Depends(get_db)):
    before = get_profile(db, application_id)
    resume = db.execute("SELECT id, extracted_text FROM resumes WHERE application_id = ?", (application_id,)).fetchone()
    result, verification, state = extraction.extract(resume["extracted_text"])
    email = verified_email(result, verification)
    conflict = None
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = get_profile(db, application_id)
        if current["correction_version"] != before["correction_version"] or current["candidate_version"] != before["candidate_version"]:
            raise api_error(409, "STALE_VERSION", "Someone else updated this record. Reload and try again.")
        if email:
            other = db.execute("SELECT id FROM candidates WHERE email_normalized = ? AND id != ?",
                               (email.casefold(), current["candidate_id"])).fetchone()
            if other:
                conflict = candidate_reference(db, other["id"])
            else:
                correction_rows = db.execute(
                    """SELECT f.corrected_values FROM field_corrections f
                       JOIN applications a ON a.id = f.application_id WHERE a.candidate_id = ?""",
                    (current["candidate_id"],),
                ).fetchall()
                email_corrected = any("email" in json.loads(row["corrected_values"]) for row in correction_rows)
                old = db.execute("SELECT email_display FROM candidates WHERE id = ?", (current["candidate_id"],)).fetchone()
                if not email_corrected and old["email_display"] != email:
                    db.execute("UPDATE candidates SET email_display = ?, email_normalized = ?, version = version + 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                               (email, email.casefold(), current["candidate_id"]))
        final_state = "EMAIL_CONFLICT" if conflict else state
        save_attempt(db, resume["id"], result, verification, final_state,
                     "EMAIL_ALREADY_IN_USE" if conflict else None)
        db.execute("UPDATE resumes SET processing_state = ? WHERE id = ?", (final_state, resume["id"]))
    if conflict:
        raise HTTPException(status_code=409, detail={
            "code": "EMAIL_ALREADY_IN_USE",
            "message": "This email belongs to an existing candidate. The application was kept without merging.",
            "existing_candidate": conflict,
        })
    return get_profile(db, application_id)
