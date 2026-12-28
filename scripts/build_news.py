#!/usr/bin/env python3
"""Validate news/posts.json and write the Atom feeds news/feed.de.xml and feed.en.xml.

Run after editing posts.json and commit the feeds with the post:
    python3 scripts/build_news.py
    python3 scripts/build_news.py --check   # exit 1 if the committed feeds are stale
Spec: docs/superpowers/specs/2026-12-12-hub-news-design.md
"""
import argparse
import datetime as dt
import html as htmllib
import json
import re
import sys
from pathlib import Path

from hubsite import SITE
from make_short_links import ICON_RE

REPO = Path(__file__).resolve().parent.parent
POSTS = REPO / "news" / "posts.json"
# Tag URI authority date (RFC 4151): fixed at the day the news area was created.
TAG = "tag:freax.games,2026:news/"
MAX_ENTRIES = 20
MAX_IMAGES = 3
MAX_IMAGE_WIDTH = 1280
MAX_IMAGE_BYTES = 200 * 1024
IMAGE_DIR = "news/img/"
# Material already in the repo (gallery shots, card screenshots) may illustrate a post:
# nothing is re-encoded there, so only the weight is capped.
MAX_REPO_IMAGE_BYTES = 400 * 1024
REPO_IMAGE_EXT = (".webp", ".png", ".jpg")
FIELDS = {"id", "date", "game", "title", "text", "images", "video", "play", "beta"}
BETA_SUFFIX = " (Beta)"
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
YT_RE = re.compile(
    r"^https://(?:www\.)?youtube\.com/watch\?v=([\w-]{6,})"
    r"|^https://youtu\.be/([\w-]{6,})"
    r"|^https://(?:www\.)?youtube\.com/shorts/([\w-]{6,})"
)
STRINGS = {
    "de": {"subtitle": "Was es Neues gibt auf freax.games", "play": "Jetzt spielen",
           "video": "Video ansehen"},
    "en": {"subtitle": "What is new on freax.games", "play": "Play it",
           "video": "Watch the video"},
}


def load_posts(path: Path = POSTS) -> list[dict]:
    return json.loads(path.read_text())


def card_slugs(index_html: str) -> set[str]:
    """The game slugs that have a card on the hub (same source as the short links)."""
    return {m.group(1) for m in ICON_RE.finditer(index_html)}


def youtube_id(url: str) -> str | None:
    m = YT_RE.match(url or "")
    return next((g for g in m.groups() if g), None) if m else None


def escape_and_bold(text: str) -> str:
    """Mirror of escapeAndBold in news/news-core.js: escape, then **bold** -> <strong>."""
    escaped = htmllib.escape(text or "")
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)


def _news_img_errors(rel: str, path: Path) -> list[str]:
    """The strict rule for hand-made images in news/img/: webp, 1280 px, 200 KB."""
    if not rel.endswith(".webp"):
        return [f"image {rel!r} must be a .webp under {IMAGE_DIR}"]
    if not path.exists():
        return [f"image {rel} not found"]
    from PIL import Image  # only needed when a post has images

    with Image.open(path) as img:
        if img.width > MAX_IMAGE_WIDTH:
            return [f"image {rel} is {img.width} px wide (max {MAX_IMAGE_WIDTH})"]
    size = path.stat().st_size
    if size > MAX_IMAGE_BYTES:
        return [f"image {rel} is {size // 1024} KB (max {MAX_IMAGE_BYTES // 1024} KB)"]
    return []


def _image_errors(rel, root: Path) -> list[str]:
    if not isinstance(rel, str) or not rel:
        return [f"image {rel!r} must be a path in this repo"]
    path = root / rel
    if rel.startswith(IMAGE_DIR):
        return _news_img_errors(rel, path)
    # Anywhere else in the repo: reuse what is already committed, as it is.
    if rel.startswith("/") or ".." in rel.split("/") or not rel.endswith(REPO_IMAGE_EXT):
        return [f"image {rel!r} must be a repo path ending in "
                f"{', '.join(REPO_IMAGE_EXT)}"]
    if not path.exists():
        return [f"image {rel} not found"]
    size = path.stat().st_size
    if size > MAX_REPO_IMAGE_BYTES:
        return [f"image {rel} is {size // 1024} KB "
                f"(max {MAX_REPO_IMAGE_BYTES // 1024} KB)"]
    return []


def validate(posts: list[dict], card_slugs: set[str], root: Path = REPO) -> list[str]:
    """Error strings, one per broken field; empty when every post is valid."""
    if not isinstance(posts, list):
        return ["posts.json: not a list of posts"]
    errors: list[str] = []
    seen: set[str] = set()
    prev = None  # date of the post above: posts run newest first
    for i, post in enumerate(posts):
        label = f"post #{i + 1}"
        if not isinstance(post, dict):
            errors.append(f"{label}: not an object")
            continue
        pid = post.get("id")
        if isinstance(pid, str) and pid:
            label = pid
        else:
            errors.append(f"{label}: missing id")
            continue
        if pid in seen:
            errors.append(f"{label}: duplicate id")
            continue
        seen.add(pid)

        def err(msg, label=label):
            errors.append(f"{label}: {msg}")

        unknown = sorted(set(post) - FIELDS)
        if unknown:
            err(f"unknown field(s) {', '.join(unknown)}")

        date = post.get("date")
        try:
            dated = isinstance(date, str) and DATE_RE.fullmatch(date) and dt.date.fromisoformat(date)
        except ValueError:
            dated = None
        if not dated:
            err(f"date {date!r} is not a YYYY-MM-DD date")
        elif not pid.startswith(date):
            err(f"id must start with the date {date}")
        elif prev and date > prev:
            err(f"posts must be newest first (stands after {prev})")
        if dated:
            prev = date

        for field in ("title", "text"):
            value = post.get(field)
            if not isinstance(value, dict):
                err(f"{field} must be an object with de and en")
                continue
            for lang in ("de", "en"):
                if not isinstance(value.get(lang), str) or not value[lang].strip():
                    err(f"{field}.{lang} is missing")

        game = post.get("game")
        if game != "hub" and game not in card_slugs:
            err(f"game {game!r} is neither 'hub' nor a hub card slug")

        images = post.get("images", [])
        if not isinstance(images, list):
            err("images must be a list")
        elif len(images) > MAX_IMAGES:
            err(f"{len(images)} images (max {MAX_IMAGES})")
        else:
            for rel in images:
                for msg in _image_errors(rel, root):
                    err(msg)

        if "beta" in post and not isinstance(post["beta"], bool):
            err(f"beta {post['beta']!r} must be true or false")

        video = post.get("video")
        if video is not None and not youtube_id(video):
            err(f"video {video!r} is not a YouTube URL")

        play = post.get("play")
        if play is not None and not (isinstance(play, str) and play.startswith("https://")):
            err(f"play {play!r} is not an https URL")
    return errors


def _content_html(post: dict, lang: str) -> str:
    parts = []
    for rel in post.get("images", [])[:1]:
        parts.append(f'<p><img src="{SITE}/{rel}" alt=""></p>')
    parts.append("<p>" + escape_and_bold(post.get("text", {}).get(lang, "")) + "</p>")
    if post.get("video"):
        parts.append(f'<p><a href="{htmllib.escape(post["video"])}">'
                     f'{STRINGS[lang]["video"]}</a></p>')
    play = post.get("play")
    if play:
        parts.append(f'<p><a href="{htmllib.escape(play)}">{STRINGS[lang]["play"]}</a></p>')
    return "".join(parts)


def _xml(text: str) -> str:
    return htmllib.escape(text, quote=False)


def feed_title(post: dict, lang: str) -> str:
    """The post title as a feed reader sees it; a prototype says so in the title."""
    title = post.get("title", {}).get(lang, "")
    return f"{title}{BETA_SUFFIX}" if post.get("beta") else title


def atom(posts: list[dict], lang: str) -> str:
    """Atom feed of the newest MAX_ENTRIES posts in one language."""
    items = posts[:MAX_ENTRIES]
    updated = f"{items[0]['date']}T00:00:00Z" if items else "1970-01-01T00:00:00Z"
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{lang}">',
        "  <title>freax.games – News</title>",
        f'  <subtitle>{STRINGS[lang]["subtitle"]}</subtitle>',
        f'  <link rel="alternate" type="text/html" href="{SITE}/news/"/>',
        f'  <link rel="self" type="application/atom+xml" href="{SITE}/news/feed.{lang}.xml"/>',
        f"  <id>{TAG}feed.{lang}</id>",
        f"  <updated>{updated}</updated>",
        "  <author><name>freax.games</name></author>",
    ]
    for post in items:
        url = f"{SITE}/news/#{post['id']}"
        stamp = f"{post['date']}T00:00:00Z"
        out += [
            "  <entry>",
            f'    <title>{_xml(feed_title(post, lang))}</title>',
            f"    <id>{TAG}{post['id']}</id>",
            f'    <link rel="alternate" type="text/html" href="{_xml(url)}"/>',
            f"    <updated>{stamp}</updated>",
            f"    <published>{stamp}</published>",
            f'    <content type="html">{_xml(_content_html(post, lang))}</content>',
            "  </entry>",
        ]
    out.append("</feed>")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="only report whether the committed feeds are up to date")
    args = parser.parse_args(argv)

    posts = load_posts()
    errors = validate(posts, card_slugs((REPO / "index.html").read_text()))
    if errors:
        print("news/posts.json is invalid:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1

    stale = []
    for lang in ("de", "en"):
        feed = REPO / "news" / f"feed.{lang}.xml"
        want = atom(posts, lang)
        if args.check:
            if not feed.exists() or feed.read_text() != want:
                stale.append(feed.name)
            continue
        feed.write_text(want)
    if args.check:
        if stale:
            print("stale feeds (run python3 scripts/build_news.py): " + ", ".join(stale),
                  file=sys.stderr)
            return 1
        print(f"feeds in sync with {len(posts)} post(s)")
        return 0
    print(f"{len(posts)} post(s) → news/feed.de.xml, news/feed.en.xml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
