import sqlite3
import uuid
import re
from difflib import SequenceMatcher


SEED_SKILLS = (
    ("Software", (("Python", ()), ("JavaScript", ("JS",)), ("TypeScript", ("TS",)),
                  ("Java", ()), ("C", ()), ("C++", ()), ("C#", ()), (".NET", ()),
                  ("Node.js", ()), ("Angular", ()), ("HTML", ()), ("CSS", ()),
                  ("Application Programming Interface", ("API",)))),
    ("Data", (("SQL", ("Structured Query Language",)), ("Data Analysis", ()),
              ("Data Engineering", ()), ("Business Intelligence", ("BI",)))),
    ("AI", (("Retrieval-Augmented Generation", ("RAG",)), ("Large Language Model", ("LLM", "Large Language Models")),
            ("Artificial Intelligence", ("AI",)), ("Machine Learning", ("ML",)),
            ("Natural Language Processing", ("NLP",)), ("Deep Learning", ()))),
    ("Cloud", (("Amazon Web Services", ("AWS",)), ("Microsoft Azure", ("Azure",)),
               ("Google Cloud Platform", ("GCP",)), ("Docker", ()), ("Kubernetes", ("K8s",)))),
    ("Testing", (("Quality Assurance", ("QA",)), ("Software Testing", ()),
                 ("Test Automation", ()))),
    ("Business", (("Business Analysis", ("BA",)), ("Business Analyst", ("BA",)),
                  ("Project Management", ("PM",)), ("Product Management", ("PM",)),
                  ("Stakeholder Management", ()))),
    ("HR", (("Human Resources", ("HR",)), ("Recruitment", ()), ("Talent Acquisition", ()))),
    ("Finance", (("Financial Analysis", ()), ("Accounting", ()), ("Budgeting", ()))),
    ("Sales", (("Sales", ()), ("Customer Relationship Management", ("CRM",)),
               ("Negotiation", ()))),
    ("Marketing", (("Digital Marketing", ()), ("Search Engine Optimization", ("SEO",)),
                   ("Content Marketing", ()))),
    ("Design", (("User Experience", ("UX",)), ("User Interface", ("UI",)),
                ("Graphic Design", ()))),
    ("Operations", (("Supply Chain Management", ("SCM",)), ("Operations Management", ()),
                    ("Process Improvement", ()))),
    ("Soft skills", (("Communication", ()), ("Teamwork", ()), ("Leadership", ()),
                     ("Problem Solving", ()))),
)


def normalize_skill(name: str) -> str:
    return name.strip().casefold()


def search_key(name: str) -> str:
    words = re.findall(r"[\w.+#]+", name.casefold())
    def singular(word: str) -> str:
        if len(word) > 4 and word.endswith("ies"):
            return word[:-3] + "y"
        if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "is", "us")):
            return word[:-1]
        return word
    return "".join(singular(word) for word in words)


def ambiguity_map(db: sqlite3.Connection) -> dict[str, set[str]]:
    owners: dict[str, set[str]] = {}
    for row in db.execute(
        """SELECT id AS skill_id, display_name AS name FROM skill_catalog
           UNION ALL SELECT skill_id, display_alias AS name FROM skill_aliases"""
    ):
        owners.setdefault(search_key(row["name"]), set()).add(row["skill_id"])
    return owners


def ambiguous_aliases(db: sqlite3.Connection, skill_id: str,
                      owners: dict[str, set[str]] | None = None) -> list[str]:
    owners = owners if owners is not None else ambiguity_map(db)
    rows = db.execute(
        """SELECT display_name AS name FROM skill_catalog WHERE id = ?
           UNION ALL SELECT display_alias AS name FROM skill_aliases WHERE skill_id = ?""",
        (skill_id, skill_id),
    )
    return [row["name"] for row in rows
            if search_key(row["name"]) == "ba" or len(owners[search_key(row["name"])]) > 1]


def search_skills(db: sqlite3.Connection, query: str) -> list[dict]:
    key = search_key(query)
    if not key and query.strip():
        return []
    results = []
    for row in db.execute("SELECT * FROM skill_catalog ORDER BY normalized_name"):
        skill = skill_response(db, row)
        names = [search_key(name) for name in (skill["display_name"], *skill["aliases"])]
        if not key or any(name.startswith(key) for name in names):
            results.append((0, skill))
        elif len(key) >= 6 and any(
            len(name) >= 6 and SequenceMatcher(None, key, name[:len(key) + 1]).ratio() >= 0.85
            for name in names
        ):
            results.append((1, skill))
    owners = ambiguity_map(db)
    for _, skill in results:
        skill["ambiguous_aliases"] = ambiguous_aliases(db, skill["id"], owners)
    return [skill for _, skill in sorted(results, key=lambda item: (item[0], item[1]["display_name"].casefold()))]


def exact_skills(db: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    key = search_key(name)
    if not key:
        return []
    return [row for row in db.execute("SELECT * FROM skill_catalog ORDER BY normalized_name")
            if any(search_key(value) == key for value in (
                row["display_name"], *(alias["display_alias"] for alias in db.execute(
                    "SELECT display_alias FROM skill_aliases WHERE skill_id = ?", (row["id"],)))))]


def create_skill(db: sqlite3.Connection, name: str, aliases: list[str] | None = None,
                 category: str | None = None):
    name = name.strip()
    existing = exact_skills(db, name)
    if len(existing) > 1:
        raise ValueError("This name has multiple meanings; select a catalog entry.")
    for alias in aliases or []:
        for match in exact_skills(db, alias):
            if existing and match["id"] == existing[0]["id"]:
                continue
            abbreviation = re.fullmatch(r"[a-zA-Z0-9]{2,6}", alias.strip())
            if not abbreviation or search_key(match["display_name"]) == search_key(alias):
                raise ValueError("An alias conflicts with a catalog skill; review the existing entry.")
    skill_id = existing[0]["id"] if existing else str(uuid.uuid4())
    if not existing:
        db.execute(
            "INSERT INTO skill_catalog (id, display_name, normalized_name, category) VALUES (?, ?, ?, ?)",
            (skill_id, name, normalize_skill(name), category),
        )
    for alias in aliases or []:
        if search_key(alias) != search_key(name):
            db.execute("INSERT OR IGNORE INTO skill_aliases (normalized_alias, display_alias, skill_id) VALUES (?, ?, ?)",
                       (normalize_skill(alias), alias.strip(), skill_id))
    return db.execute("SELECT * FROM skill_catalog WHERE id = ?", (skill_id,)).fetchone(), not existing


def skill_response(db: sqlite3.Connection, row) -> dict:
    return {
        "id": row["id"],
        "display_name": row["display_name"],
        "category": row["category"],
        "aliases": [alias["display_alias"] for alias in db.execute(
            "SELECT display_alias FROM skill_aliases WHERE skill_id = ? ORDER BY display_alias",
            (row["id"],),
        )],
    }


def migrate_skills(db: sqlite3.Connection) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS skill_catalog (
           id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
           normalized_name TEXT NOT NULL UNIQUE, category TEXT)"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS skill_aliases (
           normalized_alias TEXT NOT NULL, display_alias TEXT NOT NULL,
           skill_id TEXT NOT NULL REFERENCES skill_catalog(id), PRIMARY KEY (normalized_alias, skill_id))"""
    )
    if "category" not in {row["name"] for row in db.execute("PRAGMA table_info(skill_catalog)")}:
        db.execute("ALTER TABLE skill_catalog ADD COLUMN category TEXT")
    alias_columns = db.execute("PRAGMA table_info(skill_aliases)").fetchall()
    if sum(bool(row["pk"]) for row in alias_columns) == 1:
        db.execute("ALTER TABLE skill_aliases RENAME TO skill_aliases_old")
        db.execute("""CREATE TABLE skill_aliases (
            normalized_alias TEXT NOT NULL, display_alias TEXT NOT NULL,
            skill_id TEXT NOT NULL REFERENCES skill_catalog(id), PRIMARY KEY (normalized_alias, skill_id))""")
        db.execute("INSERT INTO skill_aliases SELECT normalized_alias, display_alias, skill_id FROM skill_aliases_old")
        db.execute("DROP TABLE skill_aliases_old")
    columns = {row["name"] for row in db.execute("PRAGMA table_info(job_skills)")}
    if "catalog_skill_id" not in columns:
        db.execute("ALTER TABLE job_skills ADD COLUMN catalog_skill_id TEXT REFERENCES skill_catalog(id)")
    if "requirement_type" not in columns:
        db.execute(
            """ALTER TABLE job_skills ADD COLUMN requirement_type TEXT NOT NULL DEFAULT 'must_have'
               CHECK (requirement_type IN ('must_have', 'nice_to_have'))"""
        )

    for category, entries in SEED_SKILLS:
        for name, aliases in entries:
            skill = db.execute("SELECT * FROM skill_catalog WHERE normalized_name = ?", (normalize_skill(name),)).fetchone()
            if not skill:
                skill, _ = create_skill(db, name)
                if skill["normalized_name"] != normalize_skill(name):
                    raise RuntimeError(f"Skill catalog conflict for {name}; resolve existing entries before migration.")
            db.execute("UPDATE skill_catalog SET category = COALESCE(category, ?) WHERE id = ?", (category, skill["id"]))
            for alias in aliases:
                canonical_conflicts = [row for row in db.execute("SELECT id, display_name FROM skill_catalog")
                                       if search_key(row["display_name"]) == search_key(alias) and row["id"] != skill["id"]]
                if canonical_conflicts:
                    raise RuntimeError(f"Skill catalog conflict for {alias}; resolve existing entries before migration.")
                db.execute(
                    "INSERT OR IGNORE INTO skill_aliases (normalized_alias, display_alias, skill_id) VALUES (?, ?, ?)",
                    (normalize_skill(alias), alias, skill["id"]),
                )

    identities = ambiguity_map(db)
    canonical = {search_key(row["display_name"]): row["id"]
                 for row in db.execute("SELECT id, display_name FROM skill_catalog")}
    conflicts = sorted(key for key, owners in identities.items()
                       if key in canonical and (len(owners) > 1))
    if conflicts:
        raise RuntimeError("Skill identity conflicts: " + ", ".join(conflicts) + "; resolve before migration.")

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
