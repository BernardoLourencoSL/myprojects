"""Tolerant record mapping.

Every source names its fields differently (Indeed's MCP, a pasted ad, a CSV).
Rather than a parser per source, one alias map covers them all.
"""

from __future__ import annotations

from typing import Any, Iterable

from ..models import Job

_ALIASES = {
    "title": ("title", "job_title", "jobTitle", "role", "position", "puesto", "cargo", "name"),
    "company": ("company", "company_name", "companyName", "employer", "organisation",
                "organization", "empresa", "hiring_company"),
    "location": ("location", "city", "job_location", "jobLocation", "place", "ubicacion", "localidad"),
    "url": ("url", "link", "apply_link", "applyLink", "job_url", "jobUrl", "apply_url", "href"),
    "description": ("description", "snippet", "summary", "job_description", "jobDescription",
                    "details", "descripcion", "body", "text"),
    "salary_raw": ("salary", "salary_raw", "compensation", "pay", "salario", "salary_range"),
    "job_type": ("job_type", "jobType", "employment_type", "contract_type", "tipo"),
    "posted": ("posted", "date_posted", "datePosted", "published", "posted_at", "fecha"),
    "source_ref": ("id", "job_id", "jobId", "jobkey", "job_key", "reference", "ref"),
}


def _pick(record: dict[str, Any], field: str) -> str:
    for key in _ALIASES[field]:
        if key in record and record[key] not in (None, ""):
            return str(record[key]).strip()
    # second pass, case-insensitive
    lowered = {k.lower(): v for k, v in record.items()}
    for key in _ALIASES[field]:
        v = lowered.get(key.lower())
        if v not in (None, ""):
            return str(v).strip()
    return ""


def from_records(records: Iterable[dict[str, Any]], source: str = "manual") -> list[Job]:
    jobs: list[Job] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        title = _pick(record, "title")
        company = _pick(record, "company")
        if not title or not company:
            continue          # a row without an employer and a role is not a job
        jobs.append(Job(
            title=title,
            company=company,
            location=_pick(record, "location"),
            url=_pick(record, "url"),
            source=str(record.get("source") or source),
            posted=_pick(record, "posted"),
            salary_raw=_pick(record, "salary_raw"),
            job_type=_pick(record, "job_type"),
            description=_pick(record, "description"),
            source_ref=_pick(record, "source_ref"),
        ))
    return jobs
