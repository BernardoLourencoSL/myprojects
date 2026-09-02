"""Core data types and the normalisation rules the whole pipeline depends on."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any

SOURCES = ("linkedin_alert", "linkedin_manual", "indeed", "manual", "other")

# Status vocabulary is shared with application_tracker.csv so the campaign
# manager skill can read rows written here without a translation layer.
STATUSES = (
    "NEW",
    "SHORTLISTED",
    "DISCARDED",
    "SUBMITTED",
    "IN_PROCESS",
    "REJECTED",
    "OFFER",
    "WITHDRAWN",
    "CLOSED",
)

STAGES = ("", "screening", "interview", "technical", "final", "offer_negotiation")

# Legal-form suffixes and hiring decorations that make the same employer look
# like three different ones across sources.
_COMPANY_NOISE = re.compile(
    r"\b(s\.?l\.?u?\.?|s\.?a\.?u?\.?|s\.?a\.?s\.?|b\.?v\.?|gmbh|ltd|limited|inc|llc|plc|"
    r"lda|unipessoal|group|grupo|holding|holdings|espana|spain)\b",
    re.IGNORECASE,
)
_TITLE_NOISE = re.compile(
    r"\((?:m/f/d|m/w/d|h/m/x|f/m/d|m/f|h/m|m/v)\)|\b(?:m/f/d|m/w/d|h/m/x)\b",
    re.IGNORECASE,
)
_WS = re.compile(r"\s+")


def strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def norm_text(value: str | None) -> str:
    if not value:
        return ""
    return _WS.sub(" ", strip_accents(value).lower()).strip()


def norm_company(value: str | None) -> str:
    base = norm_text(value)
    base = _COMPANY_NOISE.sub(" ", base)
    base = re.sub(r"[^a-z0-9 ]+", " ", base)
    return _WS.sub(" ", base).strip()


def norm_title(value: str | None) -> str:
    base = _TITLE_NOISE.sub(" ", value or "")
    base = norm_text(base)
    base = re.sub(r"[^a-z0-9 ]+", " ", base)
    # Seniority words stay: "head of growth" and "growth" are different jobs.
    return _WS.sub(" ", base).strip()


def norm_city(value: str | None) -> str:
    """Collapse LinkedIn/Indeed location strings to a comparable city token."""
    base = norm_text(value)
    if not base:
        return ""
    if "remote" in base or "teletrabajo" in base or "remoto" in base:
        if "madrid" not in base:
            return "remote"
    # "Madrid, Community of Madrid, Spain" -> "madrid"
    head = base.split(",")[0].strip()
    head = re.sub(r"\b(area metropolitana de|comunidad de|province of|community of)\b", "", head)
    return _WS.sub(" ", head).strip()


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Job:
    title: str
    company: str
    location: str = ""
    url: str = ""
    source: str = "manual"
    posted: str = ""
    salary_raw: str = ""
    job_type: str = ""
    description: str = ""
    source_ref: str = ""          # Indeed job_id, LinkedIn job id, Gmail message id
    captured_at: str = field(default_factory=utcnow)

    # Populated by the pipeline, not by parsers.
    fingerprint: str = ""
    score: int = 0
    band: str = ""
    reasons: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.title = (self.title or "").strip()
        self.company = (self.company or "").strip()
        self.location = (self.location or "").strip()
        if not self.fingerprint:
            self.fingerprint = self.make_fingerprint()

    def make_fingerprint(self) -> str:
        """Identity is employer + role + city, so the same job arriving from a
        LinkedIn alert and from Indeed collapses into one pipeline row."""
        key = "|".join((norm_company(self.company), norm_title(self.title), norm_city(self.location)))
        return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Job":
        allowed = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in allowed})
