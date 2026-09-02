"""Orchestration: the operations both the CLI and the MCP server expose."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from .models import Job, STAGES, STATUSES
from .parsers import from_records, parse_linkedin_alert
from .scoring import score_job
from .store import Store

DEFAULT_HOME = Path.home() / ".madrid-jobs"
FOLLOW_UP_WORKING_DAYS = 10          # the campaign rule: chase on the 10th working day


def load_profile(path: str | Path | None = None) -> dict[str, Any]:
    candidates = [Path(path)] if path else []
    candidates += [DEFAULT_HOME / "profile.json", Path.cwd() / "profile.json",
                   Path(__file__).resolve().parents[2] / "profile.json"]
    for candidate in candidates:
        if candidate and candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        "No profile.json found. Copy the one in the repo root to ~/.madrid-jobs/profile.json"
    )


def add_working_days(start: date, days: int) -> date:
    current, added = start, 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


class Pipeline:
    def __init__(self, db_path: str | Path | None = None, profile_path: str | Path | None = None):
        self.store = Store(db_path or DEFAULT_HOME / "pipeline.db")
        self.profile = load_profile(profile_path)

    def close(self) -> None:
        self.store.close()

    # -- ingestion ---------------------------------------------------------
    def _absorb(self, jobs: Iterable[Job]) -> dict[str, Any]:
        summary = {"new": 0, "updated": 0, "duplicate": 0, "jobs": []}
        for job in jobs:
            score_job(job, self.profile)
            outcome = self.store.upsert(job)
            summary[outcome] += 1
            if outcome != "duplicate":
                summary["jobs"].append({
                    "fingerprint": job.fingerprint, "title": job.title, "company": job.company,
                    "location": job.location, "score": job.score, "band": job.band,
                    "url": job.url, "flags": job.flags, "outcome": outcome,
                })
        summary["jobs"].sort(key=lambda j: -j["score"])
        return summary

    def ingest_records(self, records: list[dict[str, Any]], source: str = "manual") -> dict[str, Any]:
        return self._absorb(from_records(records, source=source))

    def ingest_linkedin_alert(self, content: str, source_ref: str = "") -> dict[str, Any]:
        return self._absorb(parse_linkedin_alert(content, source_ref=source_ref))

    def enrich(self, fingerprint: str, description: str = "", salary_raw: str = "",
               url: str = "") -> dict[str, Any] | None:
        """Attach the real ad body to a card captured from an alert, and rescore.
        This is what turns a provisional score into a decision."""
        row = self.store.get(fingerprint)
        if row is None:
            return None
        job = Job(
            title=row["title"], company=row["company"], location=row["location"],
            url=url or row["url"], source=row["source"],
            salary_raw=salary_raw or row["salary_raw"],
            description=description or row["description"],
            fingerprint=fingerprint,
        )
        score_job(job, self.profile)
        self.store.set_fields(
            fingerprint,
            description=job.description, salary_raw=job.salary_raw, url=job.url,
            score=job.score, band=job.band,
            reasons=json.dumps(job.reasons, ensure_ascii=False),
            flags=json.dumps(job.flags, ensure_ascii=False),
        )
        self.store.log(fingerprint, "enriched", f"score {row['score']} -> {job.score}")
        return self.store.get(fingerprint)

    def rescore_all(self) -> dict[str, int]:
        """Re-run scoring after a profile edit, without touching campaign state."""
        changed = 0
        for row in self.store.list(limit=10000):
            job = Job.from_dict({**row, "title": row["title"], "company": row["company"]})
            job.fingerprint = row["fingerprint"]
            score_job(job, self.profile)
            if job.score != row["score"] or job.band != row["band"]:
                self.store.set_fields(row["fingerprint"], score=job.score, band=job.band,
                                      reasons=json.dumps(job.reasons, ensure_ascii=False),
                                      flags=json.dumps(job.flags, ensure_ascii=False))
                changed += 1
        return {"rescored": changed}

    # -- campaign state ----------------------------------------------------
    def set_status(self, fingerprint: str, status: str, note: str = "",
                   when: str | None = None) -> dict[str, Any] | None:
        status = status.upper()
        if status not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        row = self.store.get(fingerprint)
        if row is None:
            return None
        today = when or date.today().isoformat()
        fields: dict[str, Any] = {"status": status}

        if status == "SUBMITTED":
            fields["date_submitted"] = today
            due = add_working_days(date.fromisoformat(today), FOLLOW_UP_WORKING_DAYS)
            fields["next_action"] = "Follow up, one line, no apology, in the language of the process"
            fields["next_action_date"] = due.isoformat()
        elif status == "IN_PROCESS":
            fields["last_response_date"] = today
            fields["stage"] = row["stage"] or "screening"
            fields["next_action"] = "Build the screening pack"
            fields["next_action_date"] = today
        elif status in ("REJECTED", "WITHDRAWN", "CLOSED"):
            fields["next_action"] = ""
            fields["next_action_date"] = ""
            fields["outcome"] = status
            if note:
                fields["learning_note"] = note
        elif status == "OFFER":
            fields["stage"] = "offer_negotiation"
            fields["last_response_date"] = today
            fields["next_action"] = "Do not accept on the call. 48 hours. Run the net maths."
            fields["next_action_date"] = today

        self.store.set_fields(fingerprint, **fields)
        self.store.log(fingerprint, status.lower(), note)
        return self.store.get(fingerprint)

    def set_stage(self, fingerprint: str, stage: str, note: str = "") -> dict[str, Any] | None:
        if stage not in STAGES:
            raise ValueError(f"stage must be one of {', '.join(s for s in STAGES if s)}")
        if self.store.get(fingerprint) is None:
            return None
        self.store.set_fields(fingerprint, stage=stage, last_response_date=date.today().isoformat())
        self.store.log(fingerprint, "stage", f"{stage} {note}".strip())
        return self.store.get(fingerprint)

    def note(self, fingerprint: str, text: str) -> bool:
        row = self.store.get(fingerprint)
        if row is None:
            return False
        existing = row["learning_note"]
        merged = f"{existing} | {text}" if existing else text
        self.store.set_fields(fingerprint, learning_note=merged)
        self.store.log(fingerprint, "note", text)
        return True

    # -- views -------------------------------------------------------------
    def view(self, status: str | None = None, band: str | None = None,
             min_score: int = 0, limit: int = 50) -> list[dict[str, Any]]:
        return self.store.list(status=status, band=band, min_score=min_score, limit=limit)

    def next_actions(self, today: str | None = None) -> dict[str, Any]:
        """What the campaign owes today: overdue chases first, then the best
        untouched roles, then the cards that cannot be judged until enriched."""
        now = date.fromisoformat(today or date.today().isoformat())
        overdue, upcoming = [], []
        for row in self.store.list(limit=10000):
            due_raw = row["next_action_date"]
            if not due_raw:
                continue
            due = date.fromisoformat(due_raw)
            entry = {"fingerprint": row["fingerprint"], "company": row["company"],
                     "role": row["title"], "status": row["status"],
                     "action": row["next_action"], "due": due_raw,
                     "days_overdue": (now - due).days}
            (overdue if due <= now else upcoming).append(entry)

        overdue.sort(key=lambda e: -e["days_overdue"])
        upcoming.sort(key=lambda e: e["due"])

        untouched = [
            {"fingerprint": r["fingerprint"], "company": r["company"], "role": r["title"],
             "score": r["score"], "band": r["band"], "url": r["url"],
             "flags": json.loads(r["flags"] or "[]")}
            for r in self.store.list(status="NEW", limit=200)
            if r["band"] in ("STRONG", "POSSIBLE")
        ][:10]

        provisional = [
            {"fingerprint": r["fingerprint"], "company": r["company"], "role": r["title"],
             "score": r["score"], "url": r["url"]}
            for r in self.store.list(status="NEW", limit=200)
            if "provisional_needs_enrichment" in json.loads(r["flags"] or "[]")
            and r["band"] in ("STRONG", "POSSIBLE", "UNKNOWN")
        ][:20]

        return {"as_of": now.isoformat(), "counts": self.store.counts(),
                "overdue": overdue, "upcoming": upcoming[:10],
                "best_untouched": untouched, "needs_enrichment": provisional}

    def detail(self, fingerprint: str) -> dict[str, Any] | None:
        row = self.store.get(fingerprint)
        if row is None:
            matches = self.store.find(fingerprint)
            if len(matches) != 1:
                return None
            row = matches[0]
        row["reasons"] = json.loads(row["reasons"] or "[]")
        row["flags"] = json.loads(row["flags"] or "[]")
        row["events"] = self.store.events(row["fingerprint"])
        return row

    def search(self, needle: str) -> list[dict[str, Any]]:
        return self.store.find(needle)

    def export_tracker(self, path: str | Path) -> dict[str, Any]:
        count = self.store.export_tracker(path)
        return {"written": count, "path": str(path)}
