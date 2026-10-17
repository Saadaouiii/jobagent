import json
import sqlite3
from dataclasses import asdict

from models import Job


class JobStore:
    def __init__(self, path="jobs.db"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS jobs ("
            " uid TEXT PRIMARY KEY,"
            " data TEXT NOT NULL,"
            " fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )

    def upsert(self, jobs):
        """Insert new jobs; if a job already exists, refresh it."""
        self.conn.executemany(
            "INSERT INTO jobs(uid, data) VALUES(?, ?) "
            "ON CONFLICT(uid) DO UPDATE SET data=excluded.data, fetched_at=CURRENT_TIMESTAMP",
            [(j.uid, json.dumps(asdict(j))) for j in jobs],
        )
        self.conn.commit()

    def recent(self, days=14):
        """Jobs fetched in the last N days (older ones are probably closed)."""
        rows = self.conn.execute(
            "SELECT data FROM jobs WHERE fetched_at >= datetime('now', ?)",
            (f"-{days} days",),
        ).fetchall()
        return [Job(**json.loads(r[0])) for r in rows]

    def count(self):
        return self.conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]