"""Parse LinkedIn job-alert emails.

This is the compliant route into LinkedIn's inventory: LinkedIn itself pushes
the jobs, by email, because you asked it to. Nothing here touches linkedin.com.

Alert emails render each job as a card: a title anchored to /jobs/view/<id>,
then the company, then the location, then chrome ("Promoted", "Easy Apply").
The parser keys off the anchor and reads the following text fragments.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser

from ..models import Job

_JOB_VIEW = re.compile(r"/jobs/view/(\d+)")
_CHROME = re.compile(
    r"^(promoted|actively hiring|actively recruiting|easy apply|be an early applicant|"
    r"view job|see all jobs|see more jobs|apply now|new|reposted|hace|ago|\d+\s*(hour|day|week|minute)s?\s*ago|"
    r"unsubscribe|manage alerts|this email was intended for)",
    re.IGNORECASE,
)
_LOCATION_HINT = re.compile(
    r"(spain|espa|madrid|barcelona|remote|remoto|h[ií]brido|hybrid|on-?site|"
    r"portugal|lisbo|porto|united kingdom|france|germany|europe)",
    re.IGNORECASE,
)
_SALARY_HINT = re.compile(r"(€|eur|\bk\b|\d{2}[.,]?\d{3})", re.IGNORECASE)


class _Cards(HTMLParser):
    """Collect an ordered stream of (kind, value) tokens: job links and text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tokens: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href") or ""
        if _JOB_VIEW.search(href):
            self._href = href
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self.tokens.append(("job", f"{self._href}\n{text}"))
            self._href, self._buf = None, []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buf.append(data)
            return
        text = re.sub(r"\s+", " ", data).strip()
        if text:
            self.tokens.append(("text", text))


def _clean_url(href: str) -> str:
    """Keep the canonical posting URL, drop the tracking tail."""
    href = html.unescape(href)
    m = _JOB_VIEW.search(href)
    return f"https://www.linkedin.com/jobs/view/{m.group(1)}/" if m else href


def parse_linkedin_alert(content: str, source_ref: str = "") -> list[Job]:
    """Accepts the HTML body of a LinkedIn alert email (plain text also works,
    degraded). Returns one Job per distinct posting."""
    if not content:
        return []

    parser = _Cards()
    parser.feed(content)
    tokens = parser.tokens

    if not any(k == "job" for k, _ in tokens):
        return _parse_plaintext(content, source_ref)

    jobs: list[Job] = []
    seen: set[str] = set()

    for index, (kind, value) in enumerate(tokens):
        if kind != "job":
            continue
        href, title = value.split("\n", 1)
        job_id = _JOB_VIEW.search(href).group(1)
        title = title.strip()
        # LinkedIn wraps the company logo in a second link to the same posting;
        # that one has no text, so the titled anchor is the one that counts.
        if not title or job_id in seen:
            continue
        seen.add(job_id)

        company, location, salary = "", "", ""
        for _, follow in _following_text(tokens, index, limit=8):
            if _CHROME.match(follow) or follow == title:
                continue
            if not company:
                company = follow
                continue
            if not location and _LOCATION_HINT.search(follow):
                location = follow
                continue
            if not salary and _SALARY_HINT.search(follow):
                salary = follow
        jobs.append(Job(
            title=title, company=company, location=location, salary_raw=salary,
            url=_clean_url(href), source="linkedin_alert", source_ref=source_ref or job_id,
        ))
    return jobs


def _following_text(tokens: list[tuple[str, str]], start: int, limit: int) -> list[tuple[str, str]]:
    out = []
    for kind, value in tokens[start + 1:]:
        if kind == "job":
            break                      # next card begins
        out.append((kind, value))
        if len(out) >= limit:
            break
    return out


def _parse_plaintext(content: str, source_ref: str) -> list[Job]:
    """Fallback for the text/plain alternative part of the alert."""
    jobs: list[Job] = []
    seen: set[str] = set()
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in content.splitlines()]
    lines = [ln for ln in lines if ln]

    for i, line in enumerate(lines):
        m = _JOB_VIEW.search(line)
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        # In the text part the title and company sit just above the link.
        context = [c for c in lines[max(0, i - 4):i] if not _CHROME.match(c) and "http" not in c]
        if not context:
            continue
        title = context[-2] if len(context) >= 2 else context[-1]
        company = context[-1] if len(context) >= 2 else ""
        location = next((c for c in context if _LOCATION_HINT.search(c)), "")
        if location in (title, company):
            location = ""
        jobs.append(Job(title=title, company=company, location=location,
                        url=_clean_url(line), source="linkedin_alert",
                        source_ref=source_ref or m.group(1)))
    return jobs
