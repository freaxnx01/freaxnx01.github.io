#!/usr/bin/env python3
"""Mirror new Games-Hub news posts to Bluesky (@freax.games).

    python3 scripts/news_bluesky.py --dry-run    # print what would be posted
    python3 scripts/news_bluesky.py              # post the posts that are due

A post is due when it is dated on or after START (no backfill of older news) and its
canonical news URL does not yet appear as a link card or link facet among the account's
last 100 posts. That feed lookup is the only state, so a rerun never double-posts.
Posts go out oldest first, at most five per run, in German, as a short text plus an
external link card (with the post image as thumbnail when it is at most 1 MB).
Login uses an app password from the environment (BLUESKY_APP_PASSWORD), never from the
repo. Without it the run is a dry run.

Spec: docs/superpowers/specs/2026-12-12-hub-news-design.md (news automation).
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from build_news import POSTS
from hubsite import SITE

REPO = Path(__file__).resolve().parent.parent
DID = "did:plc:kppkyi3j4whxpdrfe6v2o6vm"
START = "2026-12-31"
LOGIN_HOST = "https://bsky.social"
FEED_URL = ("https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"
            f"?actor={DID}&limit=100")
MAX_POSTS = 5
MAX_GRAPHEMES = 300
MAX_THUMB_BYTES = 1_000_000
TIMEOUT = 30
HASHTAGS = ("#indiedev", "#browsergame")
ELLIPSIS = "…"


def news_url(post: dict) -> str:
    """The post's permalink: the news page scrolls to the post with this id."""
    return f"{SITE}/news/#{post['id']}"


def _de(field) -> str:
    if not isinstance(field, dict):
        return ""
    return field.get("de") or field.get("en") or ""


def _plain(text: str) -> str:
    """Drop the **bold** markers; Bluesky text is plain."""
    return text.replace("**", "").strip()


def due_posts(posts: list[dict], seen_urls: set[str], start: str = START) -> list[dict]:
    """Posts dated on or after `start` whose URL is not yet on Bluesky, oldest first."""
    first = dt.date.fromisoformat(start)
    due = []
    for post in posts or []:
        if not isinstance(post, dict) or not post.get("id"):
            continue
        try:
            date = dt.date.fromisoformat(str(post.get("date")))
        except ValueError:
            continue
        if date >= first and news_url(post) not in seen_urls:
            due.append(post)
    # Stable sort keeps the file order (newest first) among posts of the same day,
    # so reversing afterwards posts the older one first.
    return sorted(due, key=lambda post: post["date"], reverse=True)[::-1]


def seen_urls(feed: dict) -> set[str]:
    """Every link card uri and link facet uri in a getAuthorFeed answer."""
    urls: set[str] = set()
    for item in (feed or {}).get("feed", []):
        post = item.get("post") or {}
        record = post.get("record") or {}
        for embed in (record.get("embed"), post.get("embed")):
            external = (embed or {}).get("external") or {}
            if external.get("uri"):
                urls.add(external["uri"])
        for facet in record.get("facets") or []:
            for feature in facet.get("features") or []:
                if feature.get("uri"):
                    urls.add(feature["uri"])
    return urls


def graphemes(text: str) -> int:
    """Conservative length: code points (never fewer than graphemes)."""
    return len(text)


def truncate(text: str, limit: int) -> str:
    """Cut `text` to `limit` characters, ending in an ellipsis; word boundary if close."""
    if limit <= 0:
        return ""
    if graphemes(text) <= limit:
        return text
    cut = text[:limit - 1].rstrip()
    space = cut.rfind(" ")
    if space > limit // 2:
        cut = cut[:space].rstrip(" ,;:.")
    return cut + ELLIPSIS


def post_text(post: dict) -> str:
    """Title, a teaser from the first paragraph and the hashtags, within 300 graphemes."""
    tags = " ".join(HASHTAGS)
    room = MAX_GRAPHEMES - graphemes(tags) - 2
    title = truncate(_plain(_de(post.get("title"))), room)
    teaser = _plain(_de(post.get("text")).split("\n\n")[0])
    teaser = truncate(teaser, room - graphemes(title) - 2)
    return "\n\n".join([part for part in (title, teaser) if part] + [tags])


def hashtag_facets(text: str) -> list[dict]:
    """Facets for our hashtags, with UTF-8 byte offsets as the protocol requires."""
    raw = text.encode("utf-8")
    facets = []
    for tag in HASHTAGS:
        needle = tag.encode("utf-8")
        start = raw.find(needle)
        if start < 0:
            continue
        facets.append({
            "index": {"byteStart": start, "byteEnd": start + len(needle)},
            "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": tag[1:]}],
        })
    return facets


def card(post: dict, thumb: dict | None = None) -> dict:
    external = {
        "uri": news_url(post),
        "title": truncate(_plain(_de(post.get("title"))), 100),
        "description": truncate(_plain(_de(post.get("text")).split("\n\n")[0]), 250),
    }
    if thumb:
        external["thumb"] = thumb
    return {"$type": "app.bsky.embed.external", "external": external}


def record(post: dict, thumb: dict | None, now: dt.datetime) -> dict:
    text = post_text(post)
    result = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "langs": ["de"],
        "createdAt": now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "embed": card(post, thumb),
    }
    facets = hashtag_facets(text)
    if facets:
        result["facets"] = facets
    return result


def thumb_path(post: dict, root: Path = REPO) -> Path | None:
    """The post's first image on disk, if there is one and it is small enough."""
    images = post.get("images") or []
    if not images:
        return None
    path = root / str(images[0]).lstrip("/")
    if not path.is_file() or path.stat().st_size > MAX_THUMB_BYTES:
        return None
    return path


MIME = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg"}


# --- network -----------------------------------------------------------------

def _request(url: str, payload=None, token: str | None = None,
             data: bytes | None = None, content_type: str = "application/json"):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
    elif data is not None:
        body = data
    if body is not None:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(url, data=body, headers=headers,
                                     method="POST" if body is not None else "GET")
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return json.loads(answer.read() or b"{}")


def fetch_feed() -> dict:
    return _request(FEED_URL)


def pds_of(session: dict) -> str:
    """The account's PDS endpoint from the didDoc of a createSession answer."""
    for service in (session.get("didDoc") or {}).get("service", []):
        if str(service.get("id", "")).endswith("#atproto_pds"):
            return service["serviceEndpoint"].rstrip("/")
    raise ValueError("no #atproto_pds service in the session's didDoc")


def login(password: str) -> tuple[str, str]:
    session = _request(f"{LOGIN_HOST}/xrpc/com.atproto.server.createSession",
                       {"identifier": DID, "password": password})
    return pds_of(session), session["accessJwt"]


def upload_thumb(pds: str, token: str, path: Path) -> dict | None:
    """Upload the image as a blob; None (no thumbnail) when anything goes wrong."""
    mime = MIME.get(path.suffix.lower())
    if not mime:
        return None
    try:
        answer = _request(f"{pds}/xrpc/com.atproto.repo.uploadBlob", token=token,
                          data=path.read_bytes(), content_type=mime)
    except (urllib.error.URLError, OSError, ValueError) as error:
        print(f"Thumbnail {path.name} could not be uploaded, posting without: {error}")
        return None
    return answer.get("blob")


def create_post(pds: str, token: str, rec: dict) -> str:
    answer = _request(f"{pds}/xrpc/com.atproto.repo.createRecord", token=token,
                      payload={"repo": DID, "collection": "app.bsky.feed.post",
                               "record": rec})
    return answer.get("uri", "")


# --- main --------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--posts", default=str(POSTS), help="the posts.json to read")
    parser.add_argument("--since", default=os.environ.get("BLUESKY_START", START),
                        help=f"first post date to mirror (default {START})")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the posts instead of posting them")
    args = parser.parse_args(argv)

    password = os.environ.get("BLUESKY_APP_PASSWORD", "")
    dry_run = args.dry_run
    if not password and not dry_run:
        print("BLUESKY_APP_PASSWORD is not set; dry run instead")
        dry_run = True

    posts = json.loads(Path(args.posts).read_text())
    try:
        seen = seen_urls(fetch_feed())
    except (urllib.error.URLError, OSError, ValueError) as error:
        if not dry_run:
            print(f"Could not read the account's feed, posting nothing: {error}",
                  file=sys.stderr)
            return 1
        print(f"Could not read the account's feed ({error}); assuming nothing posted yet")
        seen = set()

    due = due_posts(posts if isinstance(posts, list) else [], seen, args.since)
    if not due:
        print("no posts due")
        return 0
    batch = due[:MAX_POSTS]
    print(f"{len(due)} post(s) due, handling {len(batch)}")

    pds = token = ""
    if not dry_run:
        try:
            pds, token = login(password)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
            print(f"Bluesky login failed: {error}", file=sys.stderr)
            return 1

    failed = 0
    for post in batch:
        path = thumb_path(post)
        if dry_run:
            rec = record(post, None, dt.datetime.now(dt.timezone.utc))
            print(f"Would post {post['id']} ({graphemes(rec['text'])} chars, "
                  f"thumb: {path.name if path else 'none'}):")
            print(json.dumps(rec, ensure_ascii=False, indent=2))
            continue
        print(f"Posting {post['id']} to Bluesky as {news_url(post)}")
        try:
            thumb = upload_thumb(pds, token, path) if path else None
            uri = create_post(pds, token,
                              record(post, thumb, dt.datetime.now(dt.timezone.utc)))
        except (urllib.error.URLError, OSError, ValueError) as error:
            print(f"Posting {post['id']} failed: {error}", file=sys.stderr)
            failed += 1
            break
        print(f"Posted {post['id']} as {uri}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
