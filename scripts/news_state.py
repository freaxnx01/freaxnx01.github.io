#!/usr/bin/env python3
"""Write what the news autopilot must remember: when it ran, and what it was offered.

    python3 scripts/news_state.py --candidates candidates.json --run-date 2026-12-28

Every candidate entry is marked seen — picked or not — so an undated [Unreleased]
line is never offered twice. Hashes older than 180 days are forgotten again, and
the run date advances even in a week without candidates.
Spec: docs/superpowers/specs/2026-12-28-news-auto-design.md
"""
import argparse
import datetime as dt
import json
from pathlib import Path

from news_candidates import STATE, load_state

KEEP_DAYS = 180


def record(state: dict, candidates: dict, run_date: str) -> dict:
    """A new state: `run_date` as last_run, every offered hash seen, old ones pruned."""
    today = dt.date.fromisoformat(run_date)
    oldest = today - dt.timedelta(days=KEEP_DAYS)
    seen = {}
    for digest, when in (state.get("seen") or {}).items():
        try:
            if dt.date.fromisoformat(str(when)) >= oldest:
                seen[digest] = when
        except ValueError:
            continue  # an unreadable date is simply forgotten
    for found in (candidates or {}).values():
        for entry in found.get("entries", []):
            digest = entry.get("hash")
            if digest:
                seen.setdefault(digest, run_date)
    return {"last_run": run_date, "seen": seen}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", help="the candidates JSON of this run")
    parser.add_argument("--run-date", required=True, help="the run date (YYYY-MM-DD)")
    parser.add_argument("--state", default=str(STATE), help="the state file to write")
    args = parser.parse_args(argv)

    candidates = json.loads(Path(args.candidates).read_text()) if args.candidates else {}
    path = Path(args.state)
    state = record(load_state(path), candidates if isinstance(candidates, dict) else {},
                   args.run_date)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(f"{path}: last_run {state['last_run']}, {len(state['seen'])} entries seen")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
