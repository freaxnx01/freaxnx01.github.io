#!/usr/bin/env python3
"""Announce the posts of news/posts.json that are new since the previous commit on ntfy.

    python3 scripts/news_ntfy.py --old <file|-> --new news/posts.json [--dry-run]

`--old -` means there is no previous posts.json. No previous posts (missing file or an
empty list) means nothing is sent, which keeps the launch of the news area silent.
Only ids that are new are announced, so rewording, reordering or deleting a post sends
nothing. The publish token comes from the environment variable NTFY_TOKEN.

The workflow that calls this waits for the Pages deploy of the commit first, so the
click target of the push already exists. Spec:
docs/superpowers/specs/2026-12-12-hub-news-design.md
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SERVER = "https://ntfy.home.freaxnx01.ch/"
TOPIC = "freax-games"
SITE = "https://freax.games"
TAGS = ["video_game"]
TIMEOUT = 20


def load(path: str) -> list[dict] | None:
    """The posts of a posts.json, or None when there is no previous file ('-')."""
    if path == "-":
        return None
    file = Path(path)
    if not file.exists():
        return None
    posts = json.loads(file.read_text())
    return posts if isinstance(posts, list) else []


def new_ids(old: list[dict] | None, new: list[dict]) -> list[str]:
    """The ids of `new` that `old` did not have yet, newest first.

    No previous posts at all is a seed, not news: nothing is announced.
    """
    if not old:
        return []
    known = {post.get("id") for post in old if isinstance(post, dict)}
    return [post["id"] for post in new
            if isinstance(post, dict) and post.get("id") and post["id"] not in known]


def message(post: dict) -> dict:
    """The ntfy payload for one post. German, like the rest of the push channel."""
    payload = {
        "topic": TOPIC,
        "title": post.get("title", {}).get("de", ""),
        # ntfy shows plain text; the **bold** markers of the post would only be noise.
        "message": post.get("text", {}).get("de", "").replace("**", ""),
        "click": f"{SITE}/news/#{post['id']}",
        "tags": TAGS,
    }
    images = post.get("images") or []
    if images:
        payload["attach"] = f"{SITE}/{images[0]}"
    return payload


def send(payload: dict, token: str) -> None:
    request = urllib.request.Request(
        SERVER,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        status = getattr(answer, "status", None)
        if status is not None and not 200 <= status < 300:
            raise urllib.error.HTTPError(SERVER, status, "unexpected status", {}, None)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", required=True,
                        help="the previous news/posts.json, or - when there is none")
    parser.add_argument("--new", default="news/posts.json", help="the current news/posts.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the payloads instead of sending them")
    args = parser.parse_args(argv)

    new_posts = load(args.new) or []
    by_id = {post["id"]: post for post in new_posts
             if isinstance(post, dict) and post.get("id")}
    ids = new_ids(load(args.old), new_posts)
    if not ids:
        print("nothing to announce")
        return 0

    token = os.environ.get("NTFY_TOKEN", "")
    if not token and not args.dry_run:
        print("NTFY_TOKEN is not set", file=sys.stderr)
        return 1

    for post_id in ids:
        payload = message(by_id[post_id])
        if args.dry_run:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            continue
        try:
            send(payload, token)
        except (urllib.error.URLError, OSError) as error:
            print(f"ntfy refused {post_id}: {error}", file=sys.stderr)
            return 1
        print(f"announced {post_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
