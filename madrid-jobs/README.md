# madrid-jobs

A job pipeline for the Madrid search: ingest postings, dedupe them across sources,
score them against a profile, and track each application through to offer.

Ships as two interfaces over one core: a **CLI** and an **MCP server** (stdio,
zero dependencies, Python 3.10+).

## The constraint this is built around

There is no LinkedIn jobs search API you can connect to.

- LinkedIn has not offered public API access since 2015. Everything runs through
  the Partner Program. The Job Posting API that exists is inside Talent Solutions,
  built for ATS vendors to *distribute* jobs, not for anyone to *query* inventory.
  No self-serve path, no public pricing.
- Resellers that scraped it are not a safe substitute. Proxycurl, the best known,
  was sued by LinkedIn in January 2025 and shut down permanently on 4 July 2025.

So this tool does not pretend to have a LinkedIn API. It takes the three routes
that actually work and are not going to cost you the LinkedIn account recruiters
use to reach you:

| Route | What it is | Risk |
|---|---|---|
| LinkedIn job alerts by email | LinkedIn pushes matching jobs because you asked it to. Parsed from Gmail. | None. It is LinkedIn's own channel. |
| Indeed | A sanctioned search API, already available as an MCP server in Claude. Strong Madrid coverage. | None. |
| Manual capture | You paste an ad you found anywhere. | None. |

The server itself is offline by design: it holds no credentials and contacts no
external site. Claude does the fetching with connectors you already have (Gmail,
Indeed) and hands records here for normalising, scoring and tracking.

## Install

```bash
cd madrid-jobs
pip install -e .                      # or just run with PYTHONPATH=src
mkdir -p ~/.madrid-jobs && cp profile.json ~/.madrid-jobs/profile.json
```

## Register the MCP server

Claude Code:

```bash
claude mcp add madrid-jobs -- madrid-jobs-mcp
```

Claude Desktop, in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "madrid-jobs": {
      "command": "madrid-jobs-mcp",
      "args": ["--profile", "/absolute/path/to/profile.json"]
    }
  }
}
```

If you did not `pip install`, use `"command": "python3"` with
`"args": ["-m", "madrid_jobs.mcp_server"]` and set `PYTHONPATH` to the `src`
directory in the server's `env` block.

## The daily loop

1. Set up saved job alerts on LinkedIn for your Madrid searches, daily frequency.
2. Ask Claude: *read today's LinkedIn job alerts from Gmail and ingest them.*
   Claude reads the mail with the Gmail connector and calls `ingest_linkedin_alert`.
3. Ask Claude to search Indeed for the same titles and call `ingest_jobs` with the
   results. Anything already captured from LinkedIn collapses into the same row.
4. `next_actions` tells you what the day owes: overdue follow-ups first, then the
   best untouched roles, then the cards that cannot be judged yet.
5. For anything worth a decision, open the ad and have Claude call `enrich_job`
   with the body. Scores from an alert email are provisional: the card has no ad
   text in it, so a good role reads low until it is enriched. In testing a real
   Cabify-shaped role went from 46 to 88 on enrichment.
6. `set_status ... SUBMITTED` schedules the follow-up on the 10th working day.
7. `export_tracker` writes `application_tracker.csv`.

## CLI

```bash
madrid-jobs ingest-alert alert.html --ref <gmail-message-id>
madrid-jobs ingest indeed.json --source indeed
madrid-jobs list --band STRONG
madrid-jobs show <fingerprint>
madrid-jobs enrich <fingerprint> ad.txt
madrid-jobs status <fingerprint> SUBMITTED
madrid-jobs stage <fingerprint> screening
madrid-jobs next
madrid-jobs export application_tracker.csv
```

Every command takes `--json`, on either side of the subcommand.

## Scoring

`profile.json` is data, not code. It holds:

- **Hard gates**: location (Madrid or remote) and level. A Barcelona role or a
  junior title is rejected outright with the reason, not scored down.
- **Weighted signals**: level, go-to-market, creative and brand direction, sector
  affinity, structural fit, language. Terms in the title weigh more than terms in
  the body. Spanish and English terms both count, because the market is Spanish.
- **Penalties**: quota-carrying IC roles, agency account service, deep technical
  stack ownership.
- **Claim-risk flags**: these never move the score. They mark what a role will
  cost to defend in the room, which is what the screening pack needs to know.
  `team_management_claim` is the important one; `native_spanish_required`,
  `onsite_only`, `equity_offered`, `salary_below_floor` and `years_filter:N`
  round it out.

Every score carries its reasons. A bare number tells you nothing about whether to
apply. Edit the weights and run `madrid-jobs rescore` to re-run scoring across
the pipeline; campaign state is untouched.

## Fit with the campaign manager skill

The `application-campaign-manager` skill owns phase guidance: screening packs,
story selection, salary scripts, offer maths. This tool owns the record.

They share vocabulary on purpose. Statuses and stages match, and
`export_tracker` writes the columns the skill reads, so the skill can work from
this CSV without a translation layer.

**Assumption to check:** the tracker schema here was reconstructed from the field
names the skill references, since `application_tracker_README.txt` was not in
this repo. Point at the real README and the column set can be aligned exactly.

## What it deliberately does not do

- No scraping of linkedin.com, and nothing that touches your LinkedIn session.
- No applying on your behalf, no sending email, no contacting anyone. It prepares,
  records and schedules. External contact stays yours.
- No credentials of its own.

## Tests

```bash
python3 tests/test_pipeline.py        # no pytest needed
```

## Sources

- [LinkedIn API: What Exists, What's Restricted, and What Developers Use Instead (2026)](https://clura.ai/blog/linkedin-api)
- [LinkedIn API 2026: Access, Endpoints, Limits & Alternatives](https://connectsafely.ai/articles/linkedin-api-complete-guide-2026)
- [Proxycurl Is Gone: LinkedIn Data API Alternatives](https://linkedapi.io/guides/proxycurl-alternatives)
- [Best Proxycurl Alternatives (2026): After the Shutdown](https://connectsafely.ai/articles/best-proxycurl-alternative-linkedin-inbound-2026)
