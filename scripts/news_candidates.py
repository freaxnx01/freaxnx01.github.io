#!/usr/bin/env python3
"""List changelog entries per game that could become a news post.

    python3 scripts/news_candidates.py [--since YYYY-MM-DD] [--game <slug>]

Reads each hub card's CHANGELOG.md from its repo with `gh api` and prints the entries
newer than that game's last news post (or 30 days back when it has none), grouped by
game with Added first. It only *proposes* — the maintainer decides what becomes a post.
Spec: docs/superpowers/specs/2026-12-12-hub-news-design.md
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

from build_news import load_posts
from hubsite import play_repo
from make_short_links import ARTICLE_RE, ICON_RE

REPO = Path(__file__).resolve().parent.parent
OWNER = "freaxnx01"
DEFAULT_DAYS = 30
# Added first: a new feature is what friends and family want to hear about.
SECTION_ORDER = ["Added", "Fixed", "Changed", "Removed", "Deprecated", "Security"]
# "## [1.3.0] - 2026-11-20" and "## [0.4.0] - 2026-12-05 14:30"; also plain "## [Unreleased]".
VERSION_RE = re.compile(r"^##\s+\[?([^\]]+?)\]?\s*(?:-\s*(\d{4}-\d{2}-\d{2}))?(?:\s.*)?$")
SECTION_RE = re.compile(r"^###\s+(.+?)\s*$")
ENTRY_RE = re.compile(r"^-\s+(.*\S)\s*$")
EN_RE = re.compile(r"^\s+-\s+en:\s*(.*\S)\s*$")
SUB_RE = re.compile(r"^\s+-\s+")


def entries_since(changelog_md: str, since: str) -> list[dict]:
    """The changelog entries of [Unreleased] plus of every version dated after `since`.

    One dict per entry: section, text (the primary line), date (None for Unreleased).
    An ai-instructions #69 entry with an `- en:` sub-bullet also carries text_de/text_en;
    any other sub-bullet (`- img:` …) is not an entry of its own.
    """
    entries: list[dict] = []
    keep = False
    date = None
    section = None
    for line in (changelog_md or "").splitlines():
        heading = VERSION_RE.match(line) if line.startswith("## ") else None
        if heading:
            name, date = heading.group(1).strip(), heading.group(2)
            # Unreleased is always a candidate; a dated version only when it is newer.
            keep = name.lower() == "unreleased" or bool(date and date > since)
            section = None
            continue
        if line.startswith("### "):
            found = SECTION_RE.match(line)
            section = found.group(1) if found else None
            continue
        if not keep or not section:
            continue
        english = EN_RE.match(line)
        if english and entries:
            entries[-1]["text_de"] = entries[-1]["text"]
            entries[-1]["text_en"] = english.group(1)
            continue
        if SUB_RE.match(line):
            continue
        entry = ENTRY_RE.match(line)
        if entry:
            entries.append({"section": section, "text": entry.group(1), "date": date})
    return entries


def by_section(entries: list[dict]) -> dict[str, list[dict]]:
    """The entries grouped by section, Added first, unknown sections last."""
    sections = sorted({e["section"] for e in entries},
                      key=lambda s: (SECTION_ORDER.index(s) if s in SECTION_ORDER
                                     else len(SECTION_ORDER), s))
    return {s: [e for e in entries if e["section"] == s] for s in sections}


def card_repos(index_html: str) -> dict[str, str]:
    """Hub slug -> game repo, for every card on the hub."""
    repos = {}
    for block in ARTICLE_RE.findall(index_html):
        icon = ICON_RE.search(block)
        if icon:
            # Games on their own domain (Rhyflitzer) still live in game-<slug>.
            repos[icon.group(1)] = play_repo(block) or f"game-{icon.group(1)}"
    return repos


def since_for(slug: str, posts: list[dict], default: str) -> str:
    """The date of that game's newest news post, else `default`."""
    dates = [p["date"] for p in posts
             if isinstance(p, dict) and p.get("game") == slug and p.get("date")]
    return max(dates) if dates else default


def changelog(repo: str) -> str | None:
    """A repo's CHANGELOG.md from its default branch, or None when it has none."""
    try:
        done = subprocess.run(
            ["gh", "api", f"repos/{OWNER}/{repo}/contents/CHANGELOG.md",
             "--header", "Accept: application/vnd.github.raw+json"],
            capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise SystemExit("gh is not installed — needed to read the games' changelogs")
    return done.stdout if done.returncode == 0 else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", help="only entries after this date (default: per game)")
    parser.add_argument("--game", action="append", default=[],
                        help="limit to this hub slug (repeatable)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    fallback = args.since or (dt.date.today() - dt.timedelta(days=DEFAULT_DAYS)).isoformat()
    posts = load_posts()
    repos = card_repos((REPO / "index.html").read_text())
    slugs = args.game or sorted(repos)

    result = {}
    for slug in slugs:
        if slug not in repos:
            print(f"{slug}: no card on the hub", file=sys.stderr)
            continue
        text = changelog(repos[slug])
        if text is None:
            continue
        since = args.since or since_for(slug, posts, fallback)
        entries = entries_since(text, since)
        if entries:
            result[slug] = {"since": since, "entries": entries}

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if not result:
        print("no candidates — nothing new in the changelogs")
        return 0
    for slug, found in result.items():
        print(f"\n## {slug}  (since {found['since']})")
        for section, entries in by_section(found["entries"]).items():
            print(f"  {section}")
            for entry in entries:
                when = entry["date"] or "unreleased"
                print(f"    - [{when}] {entry['text']}")
                if "text_en" in entry:
                    print(f"      en: {entry['text_en']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
