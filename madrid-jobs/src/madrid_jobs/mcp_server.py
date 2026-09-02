"""MCP server over stdio, JSON-RPC hand-rolled so the thing installs with
nothing but Python. Exposes the pipeline as tools any MCP client can call.

Deliberately offline: this server holds no credentials and talks to no
external site. Claude fetches (Gmail alerts, Indeed MCP, a pasted ad) and
hands the results here for normalising, scoring, deduping and tracking.
"""

from __future__ import annotations

import json
import sys
import traceback
from typing import Any, Callable

from .pipeline import Pipeline

SERVER_NAME = "madrid-jobs"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL = "2024-11-05"

_STR = {"type": "string"}


def _tool(name: str, description: str, properties: dict[str, Any],
          required: list[str] | None = None) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": required or [],
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool("ingest_linkedin_alert",
          "Parse a LinkedIn job-alert email and add the postings to the pipeline. "
          "Pass the raw email body (HTML preferred, plain text works). Scores are "
          "provisional until the ad body is attached with enrich_job.",
          {"content": {**_STR, "description": "Raw email body from the LinkedIn alert"},
           "source_ref": {**_STR, "description": "Gmail message id, for traceability"}},
          ["content"]),

    _tool("ingest_jobs",
          "Add job records from any source (Indeed MCP results, a pasted list, a CSV). "
          "Field names are matched loosely: title/role, company/employer, location, "
          "url/apply_link, description/snippet, salary, id.",
          {"jobs": {"type": "array", "items": {"type": "object"},
                    "description": "Job records"},
           "source": {**_STR, "description": "indeed | linkedin_manual | manual | other"}},
          ["jobs"]),

    _tool("enrich_job",
          "Attach the full advert text to a role already in the pipeline and rescore it. "
          "This is what turns a provisional card score into a decision.",
          {"fingerprint": _STR,
           "description": {**_STR, "description": "Full advert body"},
           "salary_raw": _STR, "url": _STR},
          ["fingerprint"]),

    _tool("list_pipeline",
          "Show roles in the pipeline, best fit first.",
          {"status": {**_STR, "description": "NEW, SHORTLISTED, SUBMITTED, IN_PROCESS, REJECTED, OFFER..."},
           "band": {**_STR, "description": "STRONG, POSSIBLE, WEAK, NO"},
           "min_score": {"type": "integer"},
           "limit": {"type": "integer"}}),

    _tool("show_job",
          "One role in full: score, the reasons behind it, claim-risk flags and its event log.",
          {"fingerprint": {**_STR, "description": "Fingerprint, or a company/role substring"}},
          ["fingerprint"]),

    _tool("search_jobs", "Find pipeline roles by company or role text.",
          {"needle": _STR}, ["needle"]),

    _tool("set_status",
          "Move a role through the campaign. SUBMITTED automatically schedules the "
          "follow-up on the 10th working day; OFFER sets the negotiation guardrails.",
          {"fingerprint": _STR,
           "status": {**_STR, "description": "NEW|SHORTLISTED|DISCARDED|SUBMITTED|IN_PROCESS|REJECTED|OFFER|WITHDRAWN|CLOSED"},
           "note": _STR,
           "date": {**_STR, "description": "ISO date, defaults to today"}},
          ["fingerprint", "status"]),

    _tool("set_stage", "Set the interview stage for a role in process.",
          {"fingerprint": _STR,
           "stage": {**_STR, "description": "screening|interview|technical|final|offer_negotiation"},
           "note": _STR},
          ["fingerprint", "stage"]),

    _tool("add_note", "Append a learning note to a role.",
          {"fingerprint": _STR, "text": _STR}, ["fingerprint", "text"]),

    _tool("next_actions",
          "What the campaign owes today: overdue follow-ups, upcoming ones, the best "
          "untouched roles, and the cards that cannot be judged until enriched.",
          {"today": {**_STR, "description": "ISO date override, for testing"}}),

    _tool("rescore_all", "Re-run scoring after editing profile.json. Campaign state is untouched.", {}),

    _tool("export_tracker",
          "Write application_tracker.csv in the schema the campaign manager skill reads.",
          {"path": _STR}),
]


class Server:
    def __init__(self, db_path: str | None = None, profile_path: str | None = None):
        self.pipe = Pipeline(db_path=db_path, profile_path=profile_path)
        self.handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "ingest_linkedin_alert": lambda a: self.pipe.ingest_linkedin_alert(
                a["content"], a.get("source_ref", "")),
            "ingest_jobs": lambda a: self.pipe.ingest_records(
                a["jobs"], a.get("source", "manual")),
            "enrich_job": lambda a: self.pipe.enrich(
                a["fingerprint"], a.get("description", ""), a.get("salary_raw", ""), a.get("url", "")),
            "list_pipeline": lambda a: self.pipe.view(
                a.get("status"), a.get("band"), int(a.get("min_score", 0)), int(a.get("limit", 50))),
            "show_job": lambda a: self.pipe.detail(a["fingerprint"]),
            "search_jobs": lambda a: self.pipe.search(a["needle"]),
            "set_status": lambda a: self.pipe.set_status(
                a["fingerprint"], a["status"], a.get("note", ""), a.get("date")),
            "set_stage": lambda a: self.pipe.set_stage(
                a["fingerprint"], a["stage"], a.get("note", "")),
            "add_note": lambda a: {"ok": self.pipe.note(a["fingerprint"], a["text"])},
            "next_actions": lambda a: self.pipe.next_actions(a.get("today")),
            "rescore_all": lambda a: self.pipe.rescore_all(),
            "export_tracker": lambda a: self.pipe.export_tracker(
                a.get("path") or "application_tracker.csv"),
        }

    # -- protocol ----------------------------------------------------------
    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method, mid = message.get("method"), message.get("id")
        params = message.get("params") or {}

        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if requested in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
            return _ok(mid, {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            })

        if method in ("notifications/initialized", "notifications/cancelled"):
            return None                      # notifications carry no reply

        if method == "ping":
            return _ok(mid, {})

        if method == "tools/list":
            return _ok(mid, {"tools": TOOLS})

        if method == "tools/call":
            name = params.get("name")
            args = params.get("arguments") or {}
            handler = self.handlers.get(name)
            if handler is None:
                return _err(mid, -32602, f"Unknown tool: {name}")
            try:
                result = handler(args)
            except KeyError as exc:
                return _tool_error(mid, f"Missing required argument: {exc}")
            except (ValueError, FileNotFoundError) as exc:
                return _tool_error(mid, str(exc))
            except Exception:                # noqa: BLE001 - surface, never crash the server
                return _tool_error(mid, "Internal error:\n" + traceback.format_exc(limit=3))
            if result is None:
                return _tool_error(mid, "Not found. Check the fingerprint with list_pipeline.")
            text = json.dumps(result, indent=2, ensure_ascii=False, default=str)
            return _ok(mid, {"content": [{"type": "text", "text": text}], "isError": False})

        if mid is None:
            return None                      # unknown notification, stay quiet
        return _err(mid, -32601, f"Method not found: {method}")

    def serve(self, stdin=sys.stdin, stdout=sys.stdout) -> None:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                _write(stdout, _err(None, -32700, "Parse error"))
                continue
            response = self.handle(message)
            if response is not None:
                _write(stdout, response)


def _ok(mid: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def _tool_error(mid: Any, message: str) -> dict[str, Any]:
    """Tool failures are results, not transport errors: the model needs to read them."""
    return _ok(mid, {"content": [{"type": "text", "text": message}], "isError": True})


def _write(stdout, payload: dict[str, Any]) -> None:
    stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    stdout.flush()


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="madrid-jobs-mcp")
    ap.add_argument("--db")
    ap.add_argument("--profile")
    args = ap.parse_args()
    Server(db_path=args.db, profile_path=args.profile).serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
