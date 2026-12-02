import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


@contextmanager
def _connect(database_path):
    connection = sqlite3.connect(str(database_path), timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(database_path):
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    with _connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scans (
                scan_id TEXT PRIMARY KEY,
                original_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                platform TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                mobsf_hash TEXT,
                result_json TEXT,
                error_message TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_scans_created_at ON scans(created_at DESC)"
        )


def create_scan(database_path, scan_id, original_name, stored_path, platform):
    timestamp = datetime.now(timezone.utc).isoformat()
    with _connect(database_path) as connection:
        connection.execute(
            """INSERT INTO scans
               (scan_id, original_name, stored_path, platform, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'uploaded', ?, ?)""",
            (scan_id, original_name, str(stored_path), platform, timestamp, timestamp),
        )


def update_scan(database_path, scan_id, **fields):
    allowed = {"status", "mobsf_hash", "result_json", "error_message"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    assignments = ", ".join("{} = ?".format(key) for key in updates)
    values = list(updates.values()) + [scan_id]
    with _connect(database_path) as connection:
        connection.execute(
            "UPDATE scans SET {} WHERE scan_id = ?".format(assignments), values
        )


def get_scan(database_path, scan_id):
    with _connect(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM scans WHERE scan_id = ?", (scan_id,)
        ).fetchone()
    return dict(row) if row else None


def list_scans(database_path, search="", platform="", status="", limit=100):
    clauses = []
    values = []
    if search:
        clauses.append("original_name LIKE ?")
        values.append("%{}%".format(search))
    if platform:
        clauses.append("platform = ?")
        values.append(platform)
    if status:
        clauses.append("status = ?")
        values.append(status)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with _connect(database_path) as connection:
        rows = connection.execute(
            "SELECT * FROM scans{} ORDER BY created_at DESC LIMIT ?".format(where),
            values + [limit],
        ).fetchall()
    return [dict(row) for row in rows]


def dashboard_stats(database_path):
    counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Informational": 0}
    score_total = 0
    score_count = 0
    with _connect(database_path) as connection:
        completed_count = connection.execute(
            "SELECT COUNT(*) FROM scans WHERE status = 'completed'"
        ).fetchone()[0]
        rows = connection.execute(
            "SELECT result_json FROM scans WHERE status = 'completed' AND result_json IS NOT NULL"
        )
        for row in rows:
            result = json.loads(row["result_json"])
            for severity, count in (result.get("counts") or {}).items():
                if severity in counts:
                    counts[severity] += int(count)
            score = result.get("security_score")
            if isinstance(score, (int, float)):
                score_total += score
                score_count += 1
    return {
        "applications_scanned": completed_count,
        "total_vulnerabilities": sum(counts.values()),
        "severity_counts": counts,
        "average_security_score": round(score_total / score_count) if score_count else None,
    }


def decode_result(scan):
    if scan and scan.get("result_json"):
        scan["result"] = json.loads(scan.pop("result_json"))
    else:
        scan.pop("result_json", None)
    scan.pop("stored_path", None)
    scan.pop("error_message", None)
    return scan
