"""Fit scoring.

A bare number is useless in a job search: the value is knowing *why* a role
scored and what it will cost to defend in the room. Every score therefore
carries its reasons and its claim-risk flags, which is what the
application-campaign-manager skill consumes when it builds a screening pack.
"""

from __future__ import annotations

import re
from typing import Any

from .models import Job, norm_city, norm_text

BAND_STRONG, BAND_POSSIBLE, BAND_WEAK, BAND_NO = "STRONG", "POSSIBLE", "WEAK", "NO"
# A thin capture that scores low has not been judged, it has not been read.
BAND_UNKNOWN = "UNKNOWN"

_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:years|yrs|anos|años|a[nñ]os)", re.IGNORECASE)
_SALARY = re.compile(
    r"(\d{2,3})[\s.,]?(\d{3})?\s*(?:k|000)?\s*(?:-|to|a|hasta|and|y)\s*"
    r"[\u20ac$\s]*(\d{2,3})[\s.,]?(\d{3})?\s*(?:k|000)?",
    re.IGNORECASE,
)


def _hits(haystack: str, terms: list[str]) -> list[str]:
    found = []
    for term in terms:
        t = norm_text(term)
        if not t:
            continue
        pattern = r"\b" + re.escape(t).replace(r"\ ", r"\s+") + r"\b"
        if re.search(pattern, haystack):
            found.append(term)
    return found


def _parse_salary_max(text: str) -> int | None:
    """Best-effort upper bound of an advertised band, in whole euros."""
    m = _SALARY.search(text or "")
    if not m:
        return None
    hi_head, hi_tail = m.group(3), m.group(4)
    if not hi_head:
        return None
    value = int(hi_head + (hi_tail or ""))
    if value < 1000:          # "85 - 110" style, expressed in thousands
        value *= 1000
    return value if 15000 <= value <= 500000 else None


def score_job(job: Job, profile: dict[str, Any]) -> Job:
    title = norm_text(job.title)
    body = norm_text(" ".join((job.title, job.description, job.salary_raw)))
    city = norm_city(job.location)

    reasons: list[str] = []
    flags: list[str] = []
    points = 0.0

    # --- Hard gates -------------------------------------------------------
    targets = [norm_city(c) for c in profile.get("target_cities", [])]
    remote_ok = profile.get("remote_ok", True)
    location_ok = (city in targets) or (remote_ok and city == "remote") or not city
    if not location_ok:
        job.score, job.band = 0, BAND_NO
        job.reasons = [f"Location gate: '{job.location or 'unknown'}' is outside {', '.join(profile.get('target_cities', []))}"]
        job.flags = []
        return job

    excl = _hits(title, profile.get("seniority_exclude", []))
    if excl:
        job.score, job.band = 0, BAND_NO
        job.reasons = [f"Level gate: title carries {', '.join(excl)}"]
        job.flags = []
        return job

    # --- Weighted signal ---------------------------------------------------
    for group in profile.get("signals", []):
        weight = float(group.get("weight", 1))
        title_bonus = float(group.get("title_weight", weight * 2))
        label = group.get("label", "signal")
        terms = group.get("terms", [])

        in_title = _hits(title, terms)
        in_body = [t for t in _hits(body, terms) if t not in in_title]
        if in_title:
            points += title_bonus * min(len(in_title), 2)
            reasons.append(f"{label} in title: {', '.join(in_title[:3])}")
        if in_body:
            points += weight * min(len(in_body), 3)
            reasons.append(f"{label}: {', '.join(in_body[:4])}")

    # Title-only penalties. "Manager" in a job description is meaningless noise;
    # "Manager" in the title is a level statement. The two must not share a rule.
    for pen in profile.get("title_penalties", []):
        hit = _hits(title, pen.get("terms", []))
        if hit and not _hits(title, pen.get("unless", [])):
            points -= float(pen.get("weight", 8))
            reasons.append(f"Below target level: title is {', '.join(hit[:2])}, not head or director")

    for pen in profile.get("penalties", []):
        hit = _hits(body, pen.get("terms", []))
        if hit:
            points -= float(pen.get("weight", 5)) * min(len(hit), 2)
            reasons.append(f"Penalty {pen.get('label','')}: {', '.join(hit[:3])}")

    # --- Claim-risk flags (feed the defence bank, do not change the score) --
    for rule in profile.get("flags", []):
        if _hits(body, rule.get("terms", [])):
            flags.append(rule.get("code", "flag"))

    years = [int(y) for y in _YEARS.findall(body)]
    if years and max(years) >= int(profile.get("years_filter_threshold", 10)):
        flags.append(f"years_filter:{max(years)}")

    floor = profile.get("salary_floor_eur")
    sal_max = _parse_salary_max(job.salary_raw or job.description)
    if floor and sal_max:
        if sal_max < int(floor):
            points -= 12
            reasons.append(f"Advertised band tops out at EUR {sal_max:,} against a floor of EUR {int(floor):,}")
            flags.append("salary_below_floor")
        else:
            points += 6
            reasons.append(f"Advertised band reaches EUR {sal_max:,}")

    if city == "remote":
        flags.append("remote_verify_spain_contract")

    # An alert email carries a card, not an ad. Scoring the card alone
    # systematically under-rates good roles, so mark the score provisional
    # rather than let a thin capture read as a verdict.
    if len(job.description or "") < 200:
        flags.append("provisional_needs_enrichment")
        reasons.append("Score provisional: no ad body captured yet, run enrich")

    score = max(0, min(100, round(points)))
    if score >= int(profile.get("band_strong", 70)):
        band = BAND_STRONG
    elif score >= int(profile.get("band_possible", 45)):
        band = BAND_POSSIBLE
    elif score >= int(profile.get("band_weak", 25)):
        band = BAND_WEAK
    else:
        band = BAND_NO

    # A hard gate returns early with NO, which is a verdict. Reaching here with a
    # low score on a card that has no advert body is not a verdict: there was
    # nothing to score. Say UNKNOWN so it surfaces for enrichment instead of
    # being buried with the genuine rejections.
    if "provisional_needs_enrichment" in flags and band in (BAND_NO, BAND_WEAK):
        band = BAND_UNKNOWN

    job.score, job.band, job.reasons, job.flags = score, band, reasons, sorted(set(flags))
    return job
