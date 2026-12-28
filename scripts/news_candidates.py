#!/usr/bin/env python3
"""List changelog entries per game that could become a news post.

    python3 scripts/news_candidates.py [--since YYYY-MM-DD] [--game <slug>]
    python3 scripts/news_candidates.py --json --since-last-run --today 2026-12-28

Reads each hub card's CHANGELOG.md from its repo with `gh api` and prints the entries
newer than that game's last news post (or 30 days back when it has none), grouped by
game with Added first. It only *proposes* — a maintainer or the weekly autopilot
decides what becomes a post.
Specs: docs/superpowers/specs/2026-12-12-hub-news-design.md,
       docs/superpowers/specs/2026-12-28-news-auto-design.md
"""
import argparse
import datetime as dt
import hashlib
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
# First autopilot run, with no state yet: keep the first batch small.
FIRST_RUN_DAYS = 14
# Per game, so one long [Unreleased] section cannot fill the whole prompt.
MAX_ENTRIES_PER_GAME = 40
STATE = REPO / "news" / "auto-state.json"
EMPTY_STATE = {"last_run": None, "seen": {}}
DEFAULT_CHANGELOG = "CHANGELOG.md"
GALLERY = REPO / "gallery" / "gallery.json"
MAX_IMAGE_BYTES = 400_000
# The whole <article> this time: data-beta and data-changelog sit on the tag itself.
CARD_RE = re.compile(r'<article class="card"[^>]*>.*?</article>', re.DOTALL)
CHANGELOG_RE = re.compile(r'data-changelog="([^":]+):([^"]+)"')
BETA_RE = re.compile(r'data-beta="true"')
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


def usable_images(slug: str, gallery: dict, root: Path = REPO) -> list[dict]:
    """Images of that game a post may use: they exist and weigh less than 400 KB.

    The autopilot has no shell to check sizes, so the list it gets is pre-filtered.
    """
    paths = [(i["src"], i.get("caption", "")) for i in gallery.get(slug, [])
             if i.get("type") == "image" and i.get("src")]
    paths += [(f"assets/game-{slug}.png", ""), (f"assets/game-{slug}-icon.png", "")]
    usable = []
    for path, caption in paths:
        file = root / path
        if file.is_file() and file.stat().st_size < MAX_IMAGE_BYTES:
            usable.append({"path": path, "caption": caption})
    return usable


def card_repos(index_html: str) -> dict[str, str]:
    """Hub slug -> game repo, for every card on the hub."""
    repos = {}
    for block in ARTICLE_RE.findall(index_html):
        icon = ICON_RE.search(block)
        if icon:
            # Games on their own domain (Rhyflitzer) still live in game-<slug>.
            repos[icon.group(1)] = play_repo(block) or f"game-{icon.group(1)}"
    return repos


def card_sources(index_html: str) -> dict[str, dict]:
    """Hub slug -> {repo, path, beta}: where that card's changelog lives.

    `data-changelog="<repo>:<path>"` names another repo or a subfolder, so a card for
    a prototype inside a bigger game (Rhyflitzer Zürich) reads only its own file and
    never shares candidates with the main card.
    """
    sources = {}
    for card in CARD_RE.findall(index_html):
        icon = ICON_RE.search(card)
        if not icon:
            continue
        slug = icon.group(1)
        own = CHANGELOG_RE.search(card)
        sources[slug] = {
            "repo": own.group(1) if own else (play_repo(card) or f"game-{slug}"),
            "path": own.group(2) if own else DEFAULT_CHANGELOG,
            "beta": bool(BETA_RE.search(card)),
        }
    return sources


def entry_hash(slug: str, text: str) -> str:
    """Short, stable id of one offered entry — undated [Unreleased] lines included."""
    return hashlib.sha256(f"{slug}\n{text}".encode()).hexdigest()[:12]


def load_state(path: Path = STATE) -> dict:
    """The autopilot's run state; a missing or broken file simply means "no runs yet"."""
    try:
        state = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return dict(EMPTY_STATE, seen={})
    if not isinstance(state, dict):
        return dict(EMPTY_STATE, seen={})
    last_run = state.get("last_run")
    seen = state.get("seen")
    return {
        "last_run": last_run if isinstance(last_run, str) else None,
        "seen": seen if isinstance(seen, dict) else {},
    }


def cap(entries: list[dict], limit: int = MAX_ENTRIES_PER_GAME) -> list[dict]:
    """At most `limit` entries, Added first, so the autopilot prompt stays small."""
    ordered = [e for group in by_section(entries).values() for e in group]
    return ordered[:limit]


def since_for(slug: str, posts: list[dict], default: str) -> str:
    """The date of that game's newest news post, else `default`."""
    dates = [p["date"] for p in posts
             if isinstance(p, dict) and p.get("game") == slug and p.get("date")]
    return max(dates) if dates else default


def changelog(repo: str, path: str = DEFAULT_CHANGELOG) -> str | None:
    """A changelog from a repo's default branch, or None when that file is missing."""
    try:
        done = subprocess.run(
            ["gh", "api", f"repos/{OWNER}/{repo}/contents/{path}",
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
    parser.add_argument("--since-last-run", action="store_true",
                        help="autopilot mode: since the last run, skipping seen entries")
    parser.add_argument("--today", default=None,
                        help="the run date (YYYY-MM-DD), default today")
    parser.add_argument("--state", default=str(STATE),
                        help="the autopilot state file (news/auto-state.json)")
    args = parser.parse_args(argv)

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    state = load_state(Path(args.state)) if args.since_last_run else dict(EMPTY_STATE)
    if args.since_last_run:
        # No state yet: look 14 days back instead of the manual 30.
        run_since = state["last_run"] or (today - dt.timedelta(days=FIRST_RUN_DAYS)).isoformat()
    else:
        run_since = None
    fallback = args.since or (today - dt.timedelta(days=DEFAULT_DAYS)).isoformat()
    posts = load_posts()
    sources = card_sources((REPO / "index.html").read_text())
    slugs = args.game or sorted(sources)
    gallery = json.loads(GALLERY.read_text()) if GALLERY.is_file() else {}

    result = {}
    for slug in slugs:
        if slug not in sources:
            print(f"{slug}: no card on the hub", file=sys.stderr)
            continue
        source = sources[slug]
        text = changelog(source["repo"], source["path"])
        if text is None:
            continue
        since = args.since or run_since or since_for(slug, posts, fallback)
        entries = entries_since(text, since)
        for entry in entries:
            entry["hash"] = entry_hash(slug, entry["text"])
        # Drop what was offered before, then cap: an entry behind 40 seen ones still
        # gets its turn.
        entries = cap([e for e in entries if e["hash"] not in state["seen"]])
        if entries:
            result[slug] = {"since": since, "beta": source["beta"], "entries": entries,
                            "images": usable_images(slug, gallery)}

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
