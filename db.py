"""
db.py - SQLite storage layer for the Story Bible.

The database file (benora_bible.db) is created automatically next to this
script the first time you run the app, and is auto-loaded on every run
after that. It is .gitignore'd on purpose -- each writer who uses this
project gets their own local file with their own story data.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "benora_bible.db")

# tables that support soft-delete (undo) and tags
SOFT_DELETE_TABLES = ["characters", "places", "kingdoms", "timeline", "relationships", "chapters"]
TAGGED_TABLES = ["characters", "places", "kingdoms", "timeline"]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _column_exists(conn, table, column):
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    return column in cols


def _ensure_column(conn, table, column, coltype):
    if not _column_exists(conn, table, column):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS chapters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        number INTEGER,
        title TEXT NOT NULL,
        status TEXT DEFAULT 'Planned',
        story_year INTEGER,
        file_path TEXT,
        notes TEXT
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS kingdoms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        rulers TEXT,
        description TEXT
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS places (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        aliases TEXT,
        kingdom_id INTEGER,
        type TEXT,
        description TEXT,
        events TEXT,
        FOREIGN KEY (kingdom_id) REFERENCES kingdoms(id) ON DELETE SET NULL
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS characters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        aliases TEXT,
        birth_year INTEGER,
        status TEXT DEFAULT 'Alive',
        death_year INTEGER,
        death_chapter_id INTEGER,
        role TEXT,
        affiliation TEXT,
        physical TEXT,
        description TEXT,
        arc TEXT,
        intro_chapter_id INTEGER,
        FOREIGN KEY (death_chapter_id) REFERENCES chapters(id) ON DELETE SET NULL,
        FOREIGN KEY (intro_chapter_id) REFERENCES chapters(id) ON DELETE SET NULL
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS relationships (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        char_a_id INTEGER NOT NULL,
        char_b_id INTEGER NOT NULL,
        relation_type TEXT,
        notes TEXT,
        FOREIGN KEY (char_a_id) REFERENCES characters(id) ON DELETE CASCADE,
        FOREIGN KEY (char_b_id) REFERENCES characters(id) ON DELETE CASCADE
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS timeline (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        year INTEGER,
        title TEXT NOT NULL,
        description TEXT,
        chapter_id INTEGER,
        tag TEXT,
        FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE SET NULL
    )""")

    c.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )""")

    conn.commit()

    # ---- migrations: add new columns to existing databases safely ----
    _ensure_column(conn, "characters", "father_id", "INTEGER")
    _ensure_column(conn, "characters", "mother_id", "INTEGER")
    _ensure_column(conn, "characters", "keywords", "TEXT")           # tags
    _ensure_column(conn, "characters", "is_deleted", "INTEGER DEFAULT 0")

    _ensure_column(conn, "places", "keywords", "TEXT")
    _ensure_column(conn, "places", "is_deleted", "INTEGER DEFAULT 0")

    _ensure_column(conn, "kingdoms", "keywords", "TEXT")
    _ensure_column(conn, "kingdoms", "is_deleted", "INTEGER DEFAULT 0")

    _ensure_column(conn, "timeline", "keywords", "TEXT")
    _ensure_column(conn, "timeline", "is_deleted", "INTEGER DEFAULT 0")

    _ensure_column(conn, "relationships", "is_deleted", "INTEGER DEFAULT 0")

    _ensure_column(conn, "chapters", "word_count", "INTEGER")
    _ensure_column(conn, "chapters", "is_deleted", "INTEGER DEFAULT 0")

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------
def _insert(table, fields: dict):
    conn = get_conn()
    keys = list(fields.keys())
    placeholders = ",".join(["?"] * len(keys))
    sql = f"INSERT INTO {table} ({','.join(keys)}) VALUES ({placeholders})"
    cur = conn.execute(sql, [fields[k] for k in keys])
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def _update(table, row_id, fields: dict):
    conn = get_conn()
    keys = list(fields.keys())
    set_clause = ",".join([f"{k}=?" for k in keys])
    sql = f"UPDATE {table} SET {set_clause} WHERE id=?"
    conn.execute(sql, [fields[k] for k in keys] + [row_id])
    conn.commit()
    conn.close()


def _delete(table, row_id):
    """Hard delete -- used internally (e.g. purging trash). Prefer soft_delete()."""
    conn = get_conn()
    conn.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
    conn.commit()
    conn.close()


def _all(table, order_by="id", include_deleted=False):
    conn = get_conn()
    where = "" if include_deleted or table not in SOFT_DELETE_TABLES else "WHERE is_deleted=0 OR is_deleted IS NULL"
    rows = conn.execute(f"SELECT * FROM {table} {where} ORDER BY {order_by}").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _get(table, row_id):
    conn = get_conn()
    row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (row_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def soft_delete(table, row_id):
    """Marks a row as deleted without removing it -- can be restored later."""
    conn = get_conn()
    conn.execute(f"UPDATE {table} SET is_deleted=1 WHERE id=?", (row_id,))
    conn.commit()
    conn.close()


def restore(table, row_id):
    conn = get_conn()
    conn.execute(f"UPDATE {table} SET is_deleted=0 WHERE id=?", (row_id,))
    conn.commit()
    conn.close()


def purge(table, row_id):
    """Permanently deletes a soft-deleted row. Cannot be undone."""
    _delete(table, row_id)


def all_deleted(table):
    conn = get_conn()
    rows = conn.execute(f"SELECT * FROM {table} WHERE is_deleted=1").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def all_trash():
    """Returns {table: [rows]} for every soft-deleted item across all tables."""
    return {t: all_deleted(t) for t in SOFT_DELETE_TABLES if all_deleted(t)}


# ---------------------------------------------------------------------
# characters
# ---------------------------------------------------------------------
def add_character(fields):
    return _insert("characters", fields)

def update_character(cid, fields):
    _update("characters", cid, fields)

def delete_character(cid):
    soft_delete("characters", cid)
    # also soft-delete relationships involving this character
    for rel in relationships_for_character(cid):
        soft_delete("relationships", rel["id"])

def all_characters():
    return _all("characters", "name")

def get_character(cid):
    return _get("characters", cid)

def find_character_by_name_or_alias(name):
    name = (name or "").strip().lower()
    if not name:
        return None
    for ch in all_characters():
        if ch["name"].strip().lower() == name:
            return ch
        aliases = [a.strip().lower() for a in (ch["aliases"] or "").split(",") if a.strip()]
        if name in aliases:
            return ch
    return None

def children_of(cid):
    return [c for c in all_characters() if c.get("father_id") == cid or c.get("mother_id") == cid]

def parents_of(character):
    father = get_character(character["father_id"]) if character.get("father_id") else None
    mother = get_character(character["mother_id"]) if character.get("mother_id") else None
    return father, mother


# ---------------------------------------------------------------------
# places / kingdoms
# ---------------------------------------------------------------------
def add_place(fields):
    return _insert("places", fields)

def update_place(pid, fields):
    _update("places", pid, fields)

def delete_place(pid):
    soft_delete("places", pid)

def all_places():
    return _all("places", "name")

def get_place(pid):
    return _get("places", pid)

def places_in_kingdom(kingdom_id):
    return [p for p in all_places() if p.get("kingdom_id") == kingdom_id]

def find_place_by_name_or_alias(name):
    name = (name or "").strip().lower()
    if not name:
        return None
    for pl in all_places():
        if pl["name"].strip().lower() == name:
            return pl
        aliases = [a.strip().lower() for a in (pl["aliases"] or "").split(",") if a.strip()]
        if name in aliases:
            return pl
    return None

def add_kingdom(fields):
    return _insert("kingdoms", fields)

def update_kingdom(kid, fields):
    _update("kingdoms", kid, fields)

def delete_kingdom(kid):
    soft_delete("kingdoms", kid)

def all_kingdoms():
    return _all("kingdoms", "name")

def get_kingdom(kid):
    return _get("kingdoms", kid)


# ---------------------------------------------------------------------
# relationships
# ---------------------------------------------------------------------
def add_relationship(fields):
    return _insert("relationships", fields)

def delete_relationship(rid):
    soft_delete("relationships", rid)

def all_relationships():
    return _all("relationships", "id")

def relationships_for_character(cid):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM relationships WHERE (char_a_id=? OR char_b_id=?) AND (is_deleted=0 OR is_deleted IS NULL)",
        (cid, cid)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------
# timeline
# ---------------------------------------------------------------------
def add_timeline_event(fields):
    return _insert("timeline", fields)

def update_timeline_event(tid, fields):
    _update("timeline", tid, fields)

def delete_timeline_event(tid):
    soft_delete("timeline", tid)

def all_timeline_events():
    return _all("timeline", "year")


# ---------------------------------------------------------------------
# chapters
# ---------------------------------------------------------------------
def add_chapter(fields):
    return _insert("chapters", fields)

def update_chapter(chid, fields):
    _update("chapters", chid, fields)

def delete_chapter(chid):
    soft_delete("chapters", chid)

def all_chapters():
    return _all("chapters", "number")

def get_chapter(chid):
    return _get("chapters", chid)

def total_word_count():
    chapters = all_chapters()
    return sum(c["word_count"] or 0 for c in chapters)


# ---------------------------------------------------------------------
# settings (api key, current story year override, etc.)
# ---------------------------------------------------------------------
def get_setting(key, default=None):
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default

def set_setting(key, value):
    conn = get_conn()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------
# derived logic: aging
# ---------------------------------------------------------------------
def current_story_year():
    """The 'now' of the saga -- either manually set, or the latest chapter's year."""
    override = get_setting("current_year")
    if override:
        return int(override)
    chapters = [c for c in all_chapters() if c["story_year"] is not None]
    if chapters:
        return max(c["story_year"] for c in chapters)
    return None


def character_age_info(character, reference_year=None):
    """
    Returns (age, is_frozen, label) for a character.
    - If deceased and death_year known: age is frozen at death, label shows that.
    - Otherwise: age is computed against reference_year (defaults to current_story_year()).
    """
    if reference_year is None:
        reference_year = current_story_year()

    birth_year = character.get("birth_year")
    status = character.get("status") or "Alive"
    death_year = character.get("death_year")

    if status == "Deceased" and death_year and birth_year:
        age = death_year - birth_year
        return age, True, f"died at {age} (Year {death_year})"

    if birth_year and reference_year:
        age = reference_year - birth_year
        return age, False, f"{age} (as of Year {reference_year})"

    return None, False, "unknown"


# ---------------------------------------------------------------------
# search
# ---------------------------------------------------------------------
def _matches(row, query):
    q = query.strip().lower()
    if not q:
        return False
    for v in row.values():
        if isinstance(v, str) and q in v.lower():
            return True
    return False


def global_search(query):
    """
    Searches every field of every entity type for the query string.
    Returns a dict: {"characters": [...], "places": [...], "kingdoms": [...],
                      "timeline": [...], "relationships": [...]}
    """
    results = {
        "characters": [c for c in all_characters() if _matches(c, query)],
        "places": [p for p in all_places() if _matches(p, query)],
        "kingdoms": [k for k in all_kingdoms() if _matches(k, query)],
        "timeline": [t for t in all_timeline_events() if _matches(t, query)],
    }
    return results


def search_by_tag(tag):
    """Returns items across characters/places/kingdoms/timeline that have this tag."""
    tag = tag.strip().lower()
    results = {}
    for table_name, getter in [
        ("characters", all_characters), ("places", all_places),
        ("kingdoms", all_kingdoms), ("timeline", all_timeline_events)
    ]:
        matches = []
        for row in getter():
            keywords = [t.strip().lower() for t in (row.get("keywords") or "").split(",") if t.strip()]
            if tag in keywords:
                matches.append(row)
        if matches:
            results[table_name] = matches
    return results
