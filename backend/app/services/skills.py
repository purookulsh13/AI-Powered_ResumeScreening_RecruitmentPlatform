import sqlite3
import uuid


SEED_SKILLS = (
    ("Python", ()),
    ("JavaScript", ("JS",)),
    ("TypeScript", ()),
    ("Java", ()),
    ("SQL", ()),
    ("C", ()),
    ("C++", ()),
    ("C#", ()),
    (".NET", ()),
    ("Node.js", ()),
    ("Angular", ()),
    ("HTML", ()),
    ("CSS", ()),
)


def normalize_skill(name: str) -> str:
    return name.strip().casefold()


def find_skill(db: sqlite3.Connection, name: str):
    normalized = normalize_skill(name)
    return db.execute(
        """SELECT s.id, s.display_name, s.normalized_name
           FROM skill_catalog s
           WHERE s.normalized_name = ?
              OR EXISTS (SELECT 1 FROM skill_aliases a
                         WHERE a.skill_id = s.id AND a.normalized_alias = ?)
           LIMIT 1""",
        (normalized, normalized),
    ).fetchone()


def create_skill(db: sqlite3.Connection, name: str):
    name = name.strip()
    existing = find_skill(db, name)
    if existing:
        return existing, False
    skill_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO skill_catalog (id, display_name, normalized_name) VALUES (?, ?, ?)",
        (skill_id, name, normalize_skill(name)),
    )
    return db.execute("SELECT * FROM skill_catalog WHERE id = ?", (skill_id,)).fetchone(), True


def skill_response(db: sqlite3.Connection, row) -> dict:
    return {
        "id": row["id"],
        "display_name": row["display_name"],
        "aliases": [alias["display_alias"] for alias in db.execute(
            "SELECT display_alias FROM skill_aliases WHERE skill_id = ? ORDER BY display_alias",
            (row["id"],),
        )],
    }


def migrate_skills(db: sqlite3.Connection) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS skill_catalog (
           id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
           normalized_name TEXT NOT NULL UNIQUE)"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS skill_aliases (
           normalized_alias TEXT PRIMARY KEY, display_alias TEXT NOT NULL,
           skill_id TEXT NOT NULL REFERENCES skill_catalog(id))"""
    )
    columns = {row["name"] for row in db.execute("PRAGMA table_info(job_skills)")}
    if "catalog_skill_id" not in columns:
        db.execute("ALTER TABLE job_skills ADD COLUMN catalog_skill_id TEXT REFERENCES skill_catalog(id)")
    if "requirement_type" not in columns:
        db.execute(
            """ALTER TABLE job_skills ADD COLUMN requirement_type TEXT NOT NULL DEFAULT 'must_have'
               CHECK (requirement_type IN ('must_have', 'nice_to_have'))"""
        )

    for name, aliases in SEED_SKILLS:
        skill, _ = create_skill(db, name)
        if skill["normalized_name"] != normalize_skill(name):
            raise RuntimeError(f"Skill catalog collision for {name}; resolve it before migration.")
        for alias in aliases:
            existing = find_skill(db, alias)
            if existing and existing["id"] != skill["id"]:
                raise RuntimeError(f"Skill alias collision for {alias}; resolve it before migration.")
            db.execute(
                "INSERT OR IGNORE INTO skill_aliases (normalized_alias, display_alias, skill_id) VALUES (?, ?, ?)",
                (normalize_skill(alias), alias, skill["id"]),
            )

    for row in db.execute(
        "SELECT id, job_id, display_name FROM job_skills WHERE catalog_skill_id IS NULL ORDER BY rowid"
    ).fetchall():
        if not normalize_skill(row["display_name"]):
            raise RuntimeError("An existing job has an empty skill; resolve it before migration.")
        skill, _ = create_skill(db, row["display_name"])
        if db.execute(
            "SELECT 1 FROM job_skills WHERE job_id = ? AND catalog_skill_id = ?",
            (row["job_id"], skill["id"]),
        ).fetchone():
            raise RuntimeError(
                "An existing job contains duplicate skills or aliases; resolve them before migration."
            )
        db.execute("UPDATE job_skills SET catalog_skill_id = ? WHERE id = ?", (skill["id"], row["id"]))

    db.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS job_skills_catalog_unique ON job_skills (job_id, catalog_skill_id)"
    )
    for operation in ("INSERT", "UPDATE OF catalog_skill_id"):
        trigger = "insert" if operation == "INSERT" else "update"
        db.execute(
            f"""CREATE TRIGGER IF NOT EXISTS job_skills_catalog_{trigger}
                BEFORE {operation} ON job_skills WHEN NEW.catalog_skill_id IS NULL
                BEGIN SELECT RAISE(ABORT, 'Catalog skill is required'); END"""
        )
