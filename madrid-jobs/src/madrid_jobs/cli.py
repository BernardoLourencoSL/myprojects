"""Terminal interface. Every command also speaks --json for piping."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import Pipeline

BANDS = {"STRONG": "***", "POSSIBLE": " **", "UNKNOWN": "  ?", "WEAK": "  *", "NO": "   "}


def _emit(data, as_json: bool, renderer=None) -> None:
    if as_json or renderer is None:
        json.dump(data, sys.stdout, indent=2, ensure_ascii=False, default=str)
        sys.stdout.write("\n")
    else:
        renderer(data)


def _render_rows(rows) -> None:
    if not rows:
        print("Nothing matches.")
        return
    print(f"{'':3} {'SCORE':>5}  {'ID':16}  {'COMPANY':22}  ROLE")
    for r in rows:
        band = r.get("band", "")
        print(f"{BANDS.get(band,'   ')} {r.get('score',0):5}  {r['fingerprint']:16}  "
              f"{(r['company'] or '')[:22]:22}  {(r['title'] or '')[:46]}")
    print(f"\n{len(rows)} row(s). *** strong  ** possible  ? unread  * weak")


def _render_actions(data) -> None:
    print(f"As of {data['as_of']}   {data['counts']}\n")
    if data["overdue"]:
        print("OVERDUE")
        for e in data["overdue"]:
            print(f"  +{e['days_overdue']:>3}d  {e['company'][:20]:20} {e['status']:10} {e['action']}")
        print()
    if data["upcoming"]:
        print("UPCOMING")
        for e in data["upcoming"]:
            print(f"  {e['due']}  {e['company'][:20]:20} {e['action']}")
        print()
    if data["best_untouched"]:
        print("BEST UNTOUCHED")
        for e in data["best_untouched"]:
            flags = f"  [{', '.join(e['flags'])}]" if e["flags"] else ""
            print(f"  {e['score']:3} {e['band']:8} {e['company'][:20]:20} {e['role'][:40]}{flags}")
        print()
    if data["needs_enrichment"]:
        print("NEEDS ENRICHMENT (score is provisional until the ad body is attached)")
        for e in data["needs_enrichment"]:
            print(f"  {e['fingerprint']}  {e['company'][:20]:20} {e['url']}")


def _render_detail(row) -> None:
    if row is None:
        print("Not found.")
        return
    print(f"{row['title']} @ {row['company']}")
    print(f"  {row['location']}   {row['url']}")
    print(f"  {row['band']} {row['score']}   status={row['status']} stage={row['stage'] or '-'}")
    if row["salary_raw"]:
        print(f"  salary: {row['salary_raw']}")
    if row["flags"]:
        print(f"  flags: {', '.join(row['flags'])}")
    print("  why:")
    for reason in row["reasons"]:
        print(f"    - {reason}")
    if row["next_action"]:
        print(f"  next: {row['next_action']} (due {row['next_action_date']})")
    if row["learning_note"]:
        print(f"  notes: {row['learning_note']}")
    if row["events"]:
        print("  log:")
        for e in row["events"]:
            print(f"    {e['at'][:16]}  {e['kind']:10} {e['detail']}")


def _read_input(value: str | None) -> str:
    if value in (None, "-"):
        return sys.stdin.read()
    path = Path(value)
    return path.read_text(encoding="utf-8") if path.is_file() else value


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="madrid-jobs", description="Madrid job pipeline")
    ap.add_argument("--db", help="pipeline database (default ~/.madrid-jobs/pipeline.db)")
    ap.add_argument("--profile", help="profile.json path")
    ap.add_argument("--json", action="store_true", help="machine-readable output")

    # --json is accepted on either side of the subcommand: "list --json" is the
    # natural way to type it, and SUPPRESS keeps the subparser from resetting
    # the top-level value when the flag is absent.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="machine-readable output")

    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ingest-alert", help="parse a LinkedIn job-alert email (file, '-' for stdin)", parents=[common])
    p.add_argument("input", nargs="?", default="-")
    p.add_argument("--ref", default="", help="Gmail message id, for traceability")

    p = sub.add_parser("ingest", help="ingest a JSON array of job records", parents=[common])
    p.add_argument("input", nargs="?", default="-")
    p.add_argument("--source", default="manual")

    p = sub.add_parser("enrich", help="attach the real ad body to a card and rescore", parents=[common])
    p.add_argument("fingerprint")
    p.add_argument("input", nargs="?", default="-", help="ad text (file, '-' for stdin)")
    p.add_argument("--salary", default="")
    p.add_argument("--url", default="")

    p = sub.add_parser("list", help="show the pipeline", parents=[common])
    p.add_argument("--status")
    p.add_argument("--band")
    p.add_argument("--min-score", type=int, default=0)
    p.add_argument("--limit", type=int, default=50)

    p = sub.add_parser("show", help="one role in full, with its reasons and log", parents=[common])
    p.add_argument("fingerprint")

    p = sub.add_parser("search", help="find by company or role", parents=[common])
    p.add_argument("needle")

    p = sub.add_parser("status", help="move a role through the campaign", parents=[common])
    p.add_argument("fingerprint")
    p.add_argument("value")
    p.add_argument("--note", default="")
    p.add_argument("--date", dest="when", default=None)

    p = sub.add_parser("stage", help="set the interview stage", parents=[common])
    p.add_argument("fingerprint")
    p.add_argument("value")
    p.add_argument("--note", default="")

    p = sub.add_parser("note", help="append a learning note", parents=[common])
    p.add_argument("fingerprint")
    p.add_argument("text")

    sub.add_parser("next", help="what the campaign owes today", parents=[common])
    sub.add_parser("rescore", help="re-run scoring after editing profile.json", parents=[common])

    p = sub.add_parser("export", help="write application_tracker.csv", parents=[common])
    p.add_argument("path", nargs="?", default="application_tracker.csv")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    pipe = Pipeline(db_path=args.db, profile_path=args.profile)
    try:
        if args.cmd == "ingest-alert":
            _emit(pipe.ingest_linkedin_alert(_read_input(args.input), args.ref), args.json,
                  lambda d: (_render_rows(d["jobs"]),
                             print(f"new={d['new']} updated={d['updated']} duplicate={d['duplicate']}")))
        elif args.cmd == "ingest":
            records = json.loads(_read_input(args.input))
            if isinstance(records, dict):
                records = records.get("jobs", [records])
            _emit(pipe.ingest_records(records, args.source), args.json,
                  lambda d: (_render_rows(d["jobs"]),
                             print(f"new={d['new']} updated={d['updated']} duplicate={d['duplicate']}")))
        elif args.cmd == "enrich":
            row = pipe.enrich(args.fingerprint, _read_input(args.input), args.salary, args.url)
            if row is None:
                print(f"No role with fingerprint {args.fingerprint}", file=sys.stderr)
                return 1
            _emit(pipe.detail(args.fingerprint), args.json, _render_detail)
        elif args.cmd == "list":
            _emit(pipe.view(args.status, args.band, args.min_score, args.limit), args.json, _render_rows)
        elif args.cmd == "show":
            row = pipe.detail(args.fingerprint)
            if row is None:
                print("Not found (or ambiguous).", file=sys.stderr)
                return 1
            _emit(row, args.json, _render_detail)
        elif args.cmd == "search":
            _emit(pipe.search(args.needle), args.json, _render_rows)
        elif args.cmd == "status":
            row = pipe.set_status(args.fingerprint, args.value, args.note, args.when)
            if row is None:
                print("Not found.", file=sys.stderr)
                return 1
            _emit(pipe.detail(args.fingerprint), args.json, _render_detail)
        elif args.cmd == "stage":
            row = pipe.set_stage(args.fingerprint, args.value, args.note)
            if row is None:
                print("Not found.", file=sys.stderr)
                return 1
            _emit(pipe.detail(args.fingerprint), args.json, _render_detail)
        elif args.cmd == "note":
            if not pipe.note(args.fingerprint, args.text):
                print("Not found.", file=sys.stderr)
                return 1
            _emit({"ok": True}, args.json, lambda d: print("Noted."))
        elif args.cmd == "next":
            _emit(pipe.next_actions(), args.json, _render_actions)
        elif args.cmd == "rescore":
            _emit(pipe.rescore_all(), args.json, lambda d: print(f"Rescored {d['rescored']} role(s)."))
        elif args.cmd == "export":
            _emit(pipe.export_tracker(args.path), args.json,
                  lambda d: print(f"Wrote {d['written']} row(s) to {d['path']}"))
        return 0
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        pipe.close()


if __name__ == "__main__":
    raise SystemExit(main())
