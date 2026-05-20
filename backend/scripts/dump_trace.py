"""Dump a session's trace + booking artifacts to JSON.

Usage:
  python scripts/dump_trace.py <session_id> [--out path]

Hits the local backend (must be running). Writes a single JSON file containing
the trace entries, the booking if any, and a metadata header. Used to produce
the "Agent Trace / Logs" deliverable for the hackathon submission.

Example:
  python scripts/dump_trace.py auto-1 --out ../docs/antigravity-traces/sample-trace.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import requests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("session_id")
    parser.add_argument("--base", default="http://localhost:8001")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    base = args.base.rstrip("/")
    trace = requests.get(f"{base}/trace/{args.session_id}", timeout=10).json()
    bookings = requests.get(f"{base}/bookings", timeout=10).json()

    matched_bookings = [
        b for b in bookings.get("bookings", []) if b.get("session_id") == args.session_id
    ]

    payload = {
        "_meta": {
            "session_id": args.session_id,
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "backend": base,
            "schema_version": 1,
            "purpose": "Sahulat hackathon submission artifact: per-session agent trace + booking record.",
        },
        "trace": trace.get("entries", []),
        "bookings": matched_bookings,
        "summary": {
            "trace_entries": len(trace.get("entries", [])),
            "agents_invoked": sorted(
                {e["agent"] for e in trace.get("entries", [])}
            ),
            "booking_count": len(matched_bookings),
        },
    }

    out = args.out
    if out is None:
        out = Path(__file__).resolve().parent.parent.parent / "docs" / "antigravity-traces" / f"trace-{args.session_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, default=str))
    print(f"wrote {out} ({len(payload['trace'])} trace entries, {len(matched_bookings)} bookings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
