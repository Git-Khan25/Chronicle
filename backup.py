"""
backup.py - Export the entire database to a single JSON file (a real,
portable backup beyond just copying the .db file), and restore from one.
"""

import os
import json
import db

BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backups")

TABLES = ["chapters", "kingdoms", "places", "characters", "relationships", "timeline", "settings"]


def export_to_json(filename=None):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    data = {}
    for table in TABLES:
        if table == "settings":
            conn = db.get_conn()
            rows = conn.execute("SELECT * FROM settings").fetchall()
            conn.close()
            data[table] = [dict(r) for r in rows]
        else:
            data[table] = db._all(table, "id", include_deleted=True)

    filename = filename or "backup.json"
    out_path = os.path.join(BACKUP_DIR, filename)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return out_path


def import_from_json(file_path, wipe_existing=True):
    """
    Restores the database from a JSON backup. By default wipes existing
    data first (so IDs line up cleanly with foreign keys in the backup).
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    conn = db.get_conn()
    if wipe_existing:
        for table in TABLES:
            conn.execute(f"DELETE FROM {table}")
        conn.commit()

    for table in TABLES:
        rows = data.get(table, [])
        for row in rows:
            keys = list(row.keys())
            placeholders = ",".join(["?"] * len(keys))
            sql = f"INSERT INTO {table} ({','.join(keys)}) VALUES ({placeholders})"
            conn.execute(sql, [row[k] for k in keys])
    conn.commit()
    conn.close()
    return sum(len(data.get(t, [])) for t in TABLES)


def list_backups():
    if not os.path.exists(BACKUP_DIR):
        return []
    return sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".json"))
