SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, login_name TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('admin', 'hr')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_by TEXT REFERENCES users(id), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
    xsrf_token TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_backoff (
    login_name TEXT PRIMARY KEY, failures INTEGER NOT NULL, blocked_until REAL
);
CREATE TABLE IF NOT EXISTS access_requests (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL, work_email TEXT NOT NULL, work_email_normalized TEXT NOT NULL,
    phone TEXT NOT NULL, employee_id TEXT NOT NULL, employee_id_normalized TEXT NOT NULL,
    department TEXT NOT NULL, designation TEXT NOT NULL,
    manager_name TEXT NOT NULL, manager_email TEXT NOT NULL,
    office_location TEXT, reason TEXT, password_hash TEXT,
    status TEXT NOT NULL CHECK(status IN ('Pending', 'Approved', 'Rejected')),
    created_at TEXT NOT NULL, decided_at TEXT, decided_by TEXT REFERENCES users(id),
    approved_user_id TEXT REFERENCES users(id),
    CHECK((status = 'Pending' AND password_hash IS NOT NULL AND decided_at IS NULL
           AND decided_by IS NULL AND approved_user_id IS NULL)
       OR (status = 'Rejected' AND password_hash IS NULL AND decided_at IS NOT NULL
           AND decided_by IS NOT NULL AND approved_user_id IS NULL)
       OR (status = 'Approved' AND password_hash IS NULL AND decided_at IS NOT NULL
           AND decided_by IS NOT NULL AND approved_user_id IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS pending_request_email ON access_requests(work_email_normalized)
    WHERE status = 'Pending';
CREATE UNIQUE INDEX IF NOT EXISTS pending_request_employee ON access_requests(employee_id_normalized)
    WHERE status = 'Pending';
CREATE TABLE IF NOT EXISTS access_request_attempts (
    peer TEXT NOT NULL, attempted_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS access_request_attempts_by_time ON access_request_attempts(attempted_at);
CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY, actor_user_id TEXT REFERENCES users(id),
    action TEXT NOT NULL, target_type TEXT NOT NULL, target_id TEXT,
    changes_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_events_no_update BEFORE UPDATE ON audit_events
BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_events_no_delete BEFORE DELETE ON audit_events
BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END;
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY, recipient_user_id TEXT NOT NULL REFERENCES users(id),
    event_id TEXT NOT NULL REFERENCES audit_events(id),
    kind TEXT NOT NULL CHECK(kind IN ('ACCOUNT_CHANGED', 'LOGIN_BACKOFF')),
    created_at TEXT NOT NULL, read_at TEXT, UNIQUE(recipient_user_id, event_id)
);
CREATE TABLE IF NOT EXISTS platform_settings (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    default_theme TEXT NOT NULL CHECK(default_theme IN ('light', 'dark', 'system')),
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, title TEXT NOT NULL,
    min_experience_years REAL NOT NULL CHECK (min_experience_years >= 0),
    max_experience_years REAL NOT NULL CHECK (max_experience_years >= min_experience_years),
    created_by TEXT REFERENCES users(id), is_archived INTEGER NOT NULL DEFAULT 0 CHECK(is_archived IN (0, 1)),
    vacancies INTEGER CHECK(vacancies IS NULL OR (typeof(vacancies) = 'integer' AND vacancies > 0)),
    requirements_revision INTEGER NOT NULL DEFAULT 1, version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS saved_jobs (
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, job_id)
);
CREATE TABLE IF NOT EXISTS job_skills (
    id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL, normalized_name TEXT NOT NULL, weight REAL NOT NULL DEFAULT 1 CHECK(weight > 0),
    version INTEGER NOT NULL DEFAULT 1, UNIQUE(job_id, normalized_name)
);
CREATE TABLE IF NOT EXISTS candidates (
    id TEXT PRIMARY KEY, email_display TEXT, email_normalized TEXT UNIQUE,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL REFERENCES candidates(id),
    job_id TEXT NOT NULL REFERENCES jobs(id), status TEXT NOT NULL DEFAULT 'New'
    CHECK (status IN ('New','In Review','Shortlisted','Interview','Offer','Hired','Not Proceeding')),
    status_changed_by TEXT REFERENCES users(id), status_changed_at TEXT, version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, uploaded_by TEXT REFERENCES users(id),
    UNIQUE(candidate_id, job_id)
);
CREATE TABLE IF NOT EXISTS application_reviews (
    application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    hr_user_id TEXT NOT NULL REFERENCES users(id),
    first_reviewed_at TEXT NOT NULL,
    PRIMARY KEY (application_id, hr_user_id)
);
CREATE INDEX IF NOT EXISTS application_reviews_by_hr ON application_reviews (hr_user_id, first_reviewed_at DESC);
CREATE TABLE IF NOT EXISTS analysis_locks (
    application_id TEXT PRIMARY KEY REFERENCES applications(id),
    owner_token TEXT NOT NULL, expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS application_status_history (
    id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id),
    old_status TEXT NOT NULL CHECK (old_status IN ('New','In Review','Shortlisted','Interview','Offer','Hired','Not Proceeding')),
    new_status TEXT NOT NULL CHECK (new_status IN ('New','In Review','Shortlisted','Interview','Offer','Hired','Not Proceeding')),
    changed_by TEXT NOT NULL REFERENCES users(id), changed_at TEXT NOT NULL,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY, application_id TEXT NOT NULL UNIQUE REFERENCES applications(id),
    private_file_path TEXT NOT NULL, byte_size INTEGER NOT NULL,
    content_type TEXT NOT NULL, processing_state TEXT NOT NULL, extracted_text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS extraction_results (
    id TEXT PRIMARY KEY, resume_id TEXT NOT NULL REFERENCES resumes(id),
    data_json TEXT, verification_json TEXT, processing_state TEXT NOT NULL,
    failure_code TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS field_corrections (
    application_id TEXT PRIMARY KEY REFERENCES applications(id),
    corrected_values TEXT NOT NULL DEFAULT '{}', version INTEGER NOT NULL DEFAULT 1,
    editor_id TEXT REFERENCES users(id), edited_at TEXT
);
CREATE TABLE IF NOT EXISTS match_results (
    application_id TEXT NOT NULL REFERENCES applications(id),
    job_skill_id TEXT NOT NULL, skill_name TEXT NOT NULL,
    status TEXT NOT NULL, raw_ai_label TEXT, evidence_quote TEXT, verification TEXT,
    source_line TEXT, job_revision INTEGER NOT NULL,
    input_snapshot TEXT NOT NULL, matching_run_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (application_id, job_skill_id)
);
CREATE TABLE IF NOT EXISTS summaries (
    application_id TEXT PRIMARY KEY REFERENCES applications(id),
    summary_text TEXT NOT NULL, evidence_json TEXT NOT NULL,
    job_revision INTEGER NOT NULL, input_snapshot TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT 'legacy_ai'
);
"""
