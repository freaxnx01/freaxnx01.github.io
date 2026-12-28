#!/usr/bin/env python3
"""Guard between the news autopilot and master: check the posts Claude just wrote.

    python3 scripts/validate_news.py --old /tmp/old-posts.json --run-date 2026-12-28

`--old` is news/posts.json as it stood before the run. Everything whose id is not in
that file is a *new* post and must obey the rules below; the posts that were there
already must come back byte for byte. Exit 1 and the errors on stdout mean: do not
commit, do not push.

Pure Python; the only network call is the HTTP check of each new post's play link.
Spec: docs/superpowers/specs/2026-12-28-news-auto-design.md
"""
import argparse
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from build_news import POSTS, REPO, card_slugs, validate

MAX_NEW = 3
MAX_TITLE = 70
MAX_TEXT = 400
PLAY_HOSTS = {"freax.games", "rhyflitzer.ch"}
PLAY_SUFFIX = ".freax.games"
PLAY_TRIES = 3
PLAY_TIMEOUT = 10
ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$")
# What a post must never sound like: a commit message, an issue, code, a file name.
BANNED = [
    (re.compile(r"^(feat|fix|chore|docs|test|refactor|perf|ci|build|style)(\(|:)"),
     "reads like a commit message"),
    (re.compile(r"#\d+"), "names an issue number"),
    (re.compile(r"`"), "contains a backtick"),
    (re.compile(r"\b[\w-]+\.(?:js|mjs|cjs|ts|tsx|jsx|py|json|html|css|md|ya?ml|sh|xml|toml|txt)\b"),
     "names a file"),
]
SHARP_S = (re.compile("ß"), "uses ß — house style is ss")
# A post is public: anything that looks like a credential anywhere in it blocks the run.
TOKEN_RE = re.compile(r"sk-ant-|gh[opsu]_[A-Za-z0-9]|github_pat_|x-access-token|AUTHORIZATION|\b(?=[A-Za-z]*[0-9])(?=[0-9]*[A-Za-z])[A-Za-z0-9]{32,}\b")
USER_AGENT = "freax-games-news-validator"


def fetch(url: str) -> int:
    """The HTTP status of a GET, redirects followed. Any failure answers 0."""
    request = urllib.request.Request(url, method="GET",
                                     headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=PLAY_TIMEOUT) as answer:
            return getattr(answer, "status", 200) or 200
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, OSError, ValueError):
        return 0


DEFAULT_FETCH = fetch


def play_host_ok(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return host in PLAY_HOSTS or host.endswith(PLAY_SUFFIX)


def _play_status(url: str, get) -> int:
    """The last status of up to PLAY_TRIES tries; a flaky 503 must not fail the run."""
    status = 0
    for _ in range(PLAY_TRIES):
        try:
            status = get(url)
        except Exception:  # noqa: BLE001 - a broken fetch is just another failed try
            status = 0
        if status == 200:
            return status
    return status


def _wording_errors(post: dict, label: str) -> list[str]:
    errors = []
    for field, limit in (("title", MAX_TITLE), ("text", MAX_TEXT)):
        value = post.get(field)
        if not isinstance(value, dict):
            continue
        for lang in ("de", "en"):
            text = value.get(lang)
            if not isinstance(text, str):
                continue
            where = f"{label}: {field}.{lang}"
            if len(text) > limit:
                errors.append(f"{where} is {len(text)} characters (max {limit})")
            for pattern, why in BANNED:
                if pattern.search(text):
                    errors.append(f"{where} {why}")
            if lang == "de" and SHARP_S[0].search(text):
                errors.append(f"{where} {SHARP_S[1]}")
    return errors


def check(old: list[dict], new: list[dict], run_date: str, card_slugs: set[str],
          fetch=None, root: Path = REPO) -> list[str]:
    """Every reason not to publish `new`; an empty list means: go ahead."""
    get = fetch or DEFAULT_FETCH
    errors = list(validate(new, card_slugs, root))

    def by_id(posts):
        return {p["id"]: p for p in posts
                if isinstance(p, dict) and isinstance(p.get("id"), str)}

    before, after = by_id(old), by_id(new)
    for pid, post in before.items():
        if pid not in after:
            errors.append(f"{pid}: an existing post was removed")
        elif json.dumps(after[pid], sort_keys=True, ensure_ascii=False) != \
                json.dumps(post, sort_keys=True, ensure_ascii=False):
            errors.append(f"{pid}: an existing post was changed")

    fresh = [p for p in new if isinstance(p, dict) and p.get("id") not in before]
    if len(fresh) > MAX_NEW:
        errors.append(f"{len(fresh)} new posts (max {MAX_NEW})")
    for post in fresh:
        if TOKEN_RE.search(json.dumps(post, ensure_ascii=False)):
            errors.append(f"{post.get('id')}: contains something that looks like a token")

    games: set[str] = set()
    for post in fresh:
        pid = post.get("id")
        label = pid if isinstance(pid, str) and pid else "a new post"
        if not (isinstance(pid, str) and ID_RE.match(pid)):
            errors.append(f"{label}: id must look like YYYY-MM-DD-<slug>")
        if post.get("date") != run_date:
            errors.append(f"{label}: date {post.get('date')!r} is not the run date "
                          f"{run_date}")

        game = post.get("game")
        if isinstance(game, str):
            if game in games:
                errors.append(f"{label}: {game} gets two posts in one run (twice)")
            games.add(game)

        errors += _wording_errors(post, label)

        play = post.get("play")
        if isinstance(play, str) and play:
            if not play_host_ok(play):
                errors.append(f"{label}: play {play} is not on freax.games or rhyflitzer.ch")
            else:
                status = _play_status(play, get)
                if status != 200:
                    errors.append(f"{label}: play {play} answered {status}, not 200")
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", required=True,
                        help="news/posts.json as it was before the run")
    parser.add_argument("--run-date", required=True, help="the run date (YYYY-MM-DD)")
    parser.add_argument("--posts", default=str(POSTS), help="the posts.json to check")
    args = parser.parse_args(argv)

    old = json.loads(Path(args.old).read_text())
    new = json.loads(Path(args.posts).read_text())
    slugs = card_slugs((REPO / "index.html").read_text())
    errors = check(old if isinstance(old, list) else [],
                   new if isinstance(new, list) else [], args.run_date, slugs)
    if errors:
        print(f"{Path(args.posts)} must not be published:")
        for e in errors:
            print(f"  {e}")
        return 1

    before = {p.get("id") for p in old if isinstance(p, dict)}
    fresh = [p for p in new if isinstance(p, dict) and p.get("id") not in before]
    print(f"{len(fresh)} new post(s), all valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
