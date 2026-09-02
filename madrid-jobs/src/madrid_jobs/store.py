"""Pipeline storage.

SQLite for pipeline state and the event log; CSV export in the schema the
application-campaign-manager skill already reads, so the two systems share one
record instead of drifting apart.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .models import Job, utcnow

TRACKER_COLUMNS = [
    "company", "role", "source", "url", "location", "status", "stage",
    "fit_score", "fit_band", "date_found", "date_submitted", "last_response_date",
    "cv_version", "letter_version", "claims_used", "flags", "next_action",
    "next_action_date", "outcome", "learning_note",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    fingerprint TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    url TEXT,
    source TEXT,
    posted TEXT,
    salary_raw TEXT,
    job_type TEXT,
    description TEXT,
    source_ref TEXT,
    captured_at TEXT,
    score INTEGER DEFAULT 0,
    band TEXT DEFAULT '',
    reasons TEXT DEFAULT '[]',
    flags TEXT DEFAULT '[]',
    status TEXT DEFAULT 'NEW',
    stage TEXT DEFAULT '',
    date_submitted TEXT DEFAULT '',
    last_response_date TEXT DEFAULT '',
    cv_version TEXT DEFAULT '',
    letter_version TEXT DEFAULT '',
    claims_used TEXT DEFAULT '',
    next_action TEXT DEFAULT '',
    next_action_date TEXT DEFAULT '',
    outcome TEXT DEFAULT '',
    learning_note TEXT DEFAULT '',
    seen_count INTEGER DEFAULT 1,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_events_fp ON events(fingerprint);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    # -- write ------------------------------------------------------------
    def upsert(self, job: Job) -> str:
        """Returns 'new', 'updated' or 'duplicate'.

        A job already in the pipeline is never silently overwritten: fields the
        campaign owns (status, dates, notes) survive re-ingestion, and only
        thin fields get enriched from the newer sighting.
        """
        row = self.db.execute(
            "SELECT fingerprint, description, url, salary_raw, seen_count FROM jobs WHERE fingerprint=?",
            (job.fingerprint,),
        ).fetchone()

        if row is None:
            self.db.execute(
                """INSERT INTO jobs (fingerprint,title,company,location,url,source,posted,salary_raw,
                   job_type,description,source_ref,captured_at,score,band,reasons,flags,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (job.fingerprint, job.title, job.company, job.location, job.url, job.source,
                 job.posted, job.salary_raw, job.job_type, job.description, job.source_ref,
                 job.captured_at, job.score, job.band, json.dumps(job.reasons, ensure_ascii=False),
                 json.dumps(job.flags, ensure_ascii=False), utcnow()),
            )
            self.log(job.fingerprint, "found", f"{job.source}: {job.title} @ {job.company}")
            self.db.commit()
            return "new"

        enriched = False
        updates: dict[str, Any] = {}
        if len(job.description or "") > len(row["description"] or ""):
            updates["description"] = job.description
            enriched = True
        if job.url and not row["url"]:
            updates["url"] = job.url
            enriched = True
        if job.salary_raw and not row["salary_raw"]:
            updates["salary_raw"] = job.salary_raw
            enriched = True
        if enriched:
            updates.update({"score": job.score, "band": job.band,
                            "reasons": json.dumps(job.reasons, ensure_ascii=False),
                            "flags": json.dumps(job.flags, ensure_ascii=False)})
        updates["seen_count"] = (row["seen_count"] or 1) + 1
        updates["updated_at"] = utcnow()

        sets = ", ".join(f"{k}=?" for k in updates)
        self.db.execute(f"UPDATE jobs SET {sets} WHERE fingerprint=?",
                        (*updates.values(), job.fingerprint))
        self.db.commit()
        return "updated" if enriched else "duplicate"

    def set_fields(self, fingerprint: str, **fields: Any) -> bool:
        fields = {k: v for k, v in fields.items() if v is not None}
        if not fields:
            return False
        fields["updated_at"] = utcnow()
        sets = ", ".join(f"{k}=?" for k in fields)
        cur = self.db.execute(f"UPDATE jobs SET {sets} WHERE fingerprint=?",
                              (*fields.values(), fingerprint))
        self.db.commit()
        return cur.rowcount > 0

    def log(self, fingerprint: str, kind: str, detail: str = "") -> None:
        self.db.execute("INSERT INTO events (fingerprint,at,kind,detail) VALUES (?,?,?,?)",
                        (fingerprint, utcnow(), kind, detail))
        self.db.commit()

    # -- read -------------------------------------------------------------
    def get(self, fingerprint: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM jobs WHERE fingerprint=?", (fingerprint,)).fetchone()
        return dict(row) if row else None

    def find(self, needle: str) -> list[dict[str, Any]]:
        like = f"%{needle.lower()}%"
        rows = self.db.execute(
            """SELECT * FROM jobs WHERE lower(company) LIKE ? OR lower(title) LIKE ?
               OR fingerprint LIKE ? ORDER BY score DESC""",
            (like, like, f"{needle}%"),
        ).fetchall()
        return [dict(r) for r in rows]

    def list(self, status: str | None = None, band: str | None = None,
             min_score: int = 0, limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM jobs WHERE score >= ?"
        args: list[Any] = [min_score]
        if status:
            sql += " AND status = ?"
            args.append(status)
        if band:
            sql += " AND band = ?"
            args.append(band)
        sql += " ORDER BY CASE band WHEN 'STRONG' THEN 0 WHEN 'POSSIBLE' THEN 1 WHEN 'UNKNOWN' THEN 2 WHEN 'WEAK' THEN 3 ELSE 4 END, score DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def events(self, fingerprint: str) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM events WHERE fingerprint=? ORDER BY id", (fingerprint,)).fetchall()
        return [dict(r) for r in rows]

    def counts(self) -> dict[str, int]:
        rows = self.db.execute("SELECT status, COUNT(*) c FROM jobs GROUP BY status").fetchall()
        return {r["status"]: r["c"] for r in rows}

    # -- export -----------------------------------------------------------
    def export_tracker(self, path: str | Path, statuses: Iterable[str] | None = None) -> int:
        """Write application_tracker.csv. Only rows that are actually part of
        the campaign: raw search noise never reaches the tracker."""
        wanted = tuple(statuses) if statuses else (
            "SHORTLISTED", "SUBMITTED", "IN_PROCESS", "REJECTED", "OFFER", "WITHDRAWN", "CLOSED")
        placeholders = ",".join("?" for _ in wanted)
        rows = self.db.execute(
            f"SELECT * FROM jobs WHERE status IN ({placeholders}) ORDER BY company", wanted
        ).fetchall()

        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=TRACKER_COLUMNS)
            writer.writeheader()
            for r in rows:
                writer.writerow({
                    "company": r["company"], "role": r["title"], "source": r["source"],
                    "url": r["url"], "location": r["location"], "status": r["status"],
                    "stage": r["stage"], "fit_score": r["score"], "fit_band": r["band"],
                    "date_found": (r["captured_at"] or "")[:10],
                    "date_submitted": r["date_submitted"], "last_response_date": r["last_response_date"],
                    "cv_version": r["cv_version"], "letter_version": r["letter_version"],
                    "claims_used": r["claims_used"],
                    "flags": "; ".join(json.loads(r["flags"] or "[]")),
                    "next_action": r["next_action"], "next_action_date": r["next_action_date"],
                    "outcome": r["outcome"], "learning_note": r["learning_note"],
                })
        return len(rows)
