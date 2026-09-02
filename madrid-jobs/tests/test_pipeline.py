"""Behaviour tests. Run: python3 -m pytest tests -q  (or python3 tests/test_pipeline.py)"""

import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from madrid_jobs.models import Job                      # noqa: E402
from madrid_jobs.parsers import parse_linkedin_alert    # noqa: E402
from madrid_jobs.pipeline import Pipeline, add_working_days  # noqa: E402
from madrid_jobs.scoring import score_job, _parse_salary_max  # noqa: E402

PROFILE = ROOT / "profile.json"
FIXTURE = ROOT / "tests" / "fixtures" / "linkedin_alert.html"


def new_pipeline():
    return Pipeline(db_path=Path(tempfile.mkdtemp()) / "t.db", profile_path=PROFILE)


def test_dedupe_across_sources():
    a = Job(title="Head of Growth (m/f/d)", company="Fever Labs, S.L.",
            location="Madrid, Community of Madrid, Spain")
    b = Job(title="Head of Growth", company="Fever Labs", location="Madrid, Spain", source="indeed")
    assert a.fingerprint == b.fingerprint


def test_location_and_level_gates():
    profile = json.loads(PROFILE.read_text())
    off = score_job(Job(title="Director of Strategy", company="X", location="Barcelona, Spain"), profile)
    assert off.band == "NO" and "Location gate" in off.reasons[0]
    junior = score_job(Job(title="Junior Marketing Assistant", company="X", location="Madrid"), profile)
    assert junior.band == "NO" and "Level gate" in junior.reasons[0]


def test_salary_parsing_variants():
    assert _parse_salary_max("€90,000 - €110,000") == 110000
    assert _parse_salary_max("85k-110k") == 110000
    assert _parse_salary_max("50.000 a 60.000 EUR") == 60000
    assert _parse_salary_max("no numbers here") is None


def test_linkedin_alert_parsing():
    jobs = parse_linkedin_alert(FIXTURE.read_text())
    assert len(jobs) == 3, "logo link must not create a fourth job"
    first = jobs[0]
    assert first.title == "Head of Growth & Brand"
    assert first.company == "Cabify"
    assert first.url == "https://www.linkedin.com/jobs/view/4123456789/", "tracking params stripped"
    assert "Promoted" not in (first.company + first.location)


def test_provisional_flag_clears_on_enrichment():
    pipe = new_pipeline()
    summary = pipe.ingest_linkedin_alert(FIXTURE.read_text())
    assert summary["new"] == 3
    target = summary["jobs"][0]["fingerprint"]
    assert "provisional_needs_enrichment" in pipe.detail(target)["flags"]

    pipe.enrich(target, description=(
        "We are hiring a Head of Growth and Brand for our mobility platform in Madrid. "
        "You will own go-to-market, brand strategy and commercial strategy across Spain "
        "and Portugal. You will manage a team of six. Equity offered. " + "Context. " * 30))
    row = pipe.detail(target)
    assert "provisional_needs_enrichment" not in row["flags"]
    assert "team_management_claim" in row["flags"], "must flag the claim he has to defend"
    assert row["band"] == "STRONG"
    pipe.close()


def test_submitted_schedules_followup_on_tenth_working_day():
    pipe = new_pipeline()
    fp = pipe.ingest_linkedin_alert(FIXTURE.read_text())["jobs"][0]["fingerprint"]
    row = pipe.set_status(fp, "SUBMITTED", when="2026-09-02")   # a Wednesday
    assert row["next_action_date"] == "2026-09-16"
    assert add_working_days(date(2026, 9, 2), 10) == date(2026, 9, 16)

    actions = pipe.next_actions(today="2026-09-18")
    assert actions["overdue"] and actions["overdue"][0]["days_overdue"] == 2
    pipe.close()


def test_campaign_state_survives_reingestion():
    pipe = new_pipeline()
    fp = pipe.ingest_linkedin_alert(FIXTURE.read_text())["jobs"][0]["fingerprint"]
    pipe.set_status(fp, "SUBMITTED", when="2026-09-02")
    pipe.ingest_linkedin_alert(FIXTURE.read_text())          # same alert arrives again
    row = pipe.detail(fp)
    assert row["status"] == "SUBMITTED", "re-ingestion must never reset campaign state"
    assert row["date_submitted"] == "2026-09-02"
    pipe.close()


def test_tracker_export_excludes_raw_search_noise():
    pipe = new_pipeline()
    jobs = pipe.ingest_linkedin_alert(FIXTURE.read_text())["jobs"]
    pipe.set_status(jobs[0]["fingerprint"], "SUBMITTED")
    out = Path(tempfile.mkdtemp()) / "application_tracker.csv"
    result = pipe.export_tracker(out)
    assert result["written"] == 1, "NEW rows are search noise, not campaign rows"
    assert "company,role,source" in out.read_text().splitlines()[0]
    pipe.close()


def test_loose_field_mapping_from_indeed_style_records():
    pipe = new_pipeline()
    summary = pipe.ingest_records([
        {"jobTitle": "Director de Marketing", "company_name": "Glovo",
         "job_location": "Madrid, Spain", "applyLink": "https://es.indeed.com/x",
         "snippet": "Estrategia comercial y direccion de marca.", "jobkey": "abc123"},
        {"title": "", "company": "Broken"},                  # must be skipped
    ], source="indeed")
    assert summary["new"] == 1
    pipe.close()


if __name__ == "__main__":
    passed = failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); passed += 1; print(f"  PASS  {name}")
            except AssertionError as exc:
                failed += 1; print(f"  FAIL  {name}: {exc}")
            except Exception as exc:
                failed += 1; print(f"  ERROR {name}: {type(exc).__name__}: {exc}")
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(1 if failed else 0)
