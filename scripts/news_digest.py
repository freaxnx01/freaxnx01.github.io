#!/usr/bin/env python3
"""Build the weekly newsletter digest from news/posts.json and send it through Brevo.

    python3 scripts/news_digest.py --dry-run     # print the mail, send nothing
    python3 scripts/news_digest.py               # build and send this week's digest

The digest holds the posts of the seven days up to --today (default: today); no posts
in that window means no mail at all. The mail is German — only the
hub pages are bilingual. Sending and the subscriber list live at Brevo (France); the
API key and the list id come from the environment (BREVO_API_KEY, BREVO_LIST_ID), never
from the repo.

Spec: docs/superpowers/specs/2026-12-12-hub-news-design.md (section "Newsletter").
"""
import argparse
import datetime as dt
import html as htmllib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from build_news import BETA_SUFFIX, POSTS, escape_and_bold, youtube_id
from hubsite import SITE
from make_short_links import short_links

REPO = Path(__file__).resolve().parent.parent
API = "https://api.brevo.com/v3/emailCampaigns"
SENDER = {"name": "freax.games", "email": "news@freax.games"}
DAYS = 7
IMAGE_WIDTH = 560
# YouTube's 1280x720 still: 16:9 without the black bars of hqdefault.
THUMBNAIL = "https://i.ytimg.com/vi/{id}/maxresdefault.jpg"
TIMEOUT = 30
# Brevo replaces this placeholder with the recipient's unsubscribe link.
UNSUBSCRIBE = "{{ unsubscribe }}"
PRIVACY = f"{SITE}/privacy/"
HUB = f"{SITE}/"
TEXT = {
    "heading": "Neu auf freax.games",
    "intro": "Das gibt es diese Woche zu entdecken:",
    "play": "▶ Jetzt spielen",
    "more": "Mehr lesen",
    "video": "Video ansehen",
    "subject_one": "Neu auf freax.games: {title}",
    "subject_many": "Neu auf freax.games: {count} Neuigkeiten",
    "footer": "Du bekommst diese Mail, weil Du den Newsletter von freax.games "
              "abonniert hast.",
    "unsubscribe": "Abmelden",
    "privacy": "Datenschutz",
}
# Inline styles only: mail clients drop <style> blocks and classes.
STYLE = {
    "body": "margin:0;padding:24px 12px;background:#f4f4f6;"
            "font-family:Helvetica,Arial,sans-serif;color:#1b1c22;",
    "wrap": "max-width:600px;margin:0 auto;background:#ffffff;border-radius:12px;"
            "padding:24px;",
    "h1": "margin:0 0 0.3em;font-size:22px;",
    "intro": "margin:0 0 1.5em;color:#55565f;",
    "post": "margin:0 0 2em;padding:0 0 1.5em;border-bottom:1px solid #e4e4ea;",
    "h2": "margin:0 0 0.2em;font-size:18px;",
    "meta": "margin:0 0 0.8em;font-size:13px;color:#777880;",
    "text": "margin:0 0 0.8em;line-height:1.5;",
    "img": "display:block;width:100%;max-width:560px;height:auto;border-radius:8px;"
           "margin:0 0 0.9em;",
    "play": "display:inline-block;padding:9px 16px;background:#2f6df6;color:#ffffff;"
            "border-radius:8px;text-decoration:none;font-weight:bold;",
    "more": "color:#2f6df6;",
    "footer": "margin:0;font-size:12px;color:#77788a;line-height:1.6;",
}


def with_utm(url: str, campaign: str) -> str:
    """The link tagged so Umami can tell newsletter visits apart; YouTube stays as it is."""
    parts = urllib.parse.urlsplit(url)
    if "youtube.com" in parts.netloc or "youtu.be" in parts.netloc:
        return url
    tags = urllib.parse.urlencode({"utm_source": "newsletter", "utm_medium": "email",
                                   "utm_campaign": campaign})
    query = f"{parts.query}&{tags}" if parts.query else tags
    return urllib.parse.urlunsplit(parts._replace(query=query))


def _tag(url: str, campaign: str | None) -> str:
    return with_utm(url, campaign) if campaign else url


def card_links(index_html: str | None = None) -> dict[str, str]:
    """Hub slug -> play URL, read from the hub cards (same source as the short links)."""
    page = (REPO / "index.html").read_text() if index_html is None else index_html
    return short_links(page)


def week_posts(posts: list[dict], today: str) -> list[dict]:
    """The posts dated in the seven days up to `today` (inclusive), newest first."""
    end = dt.date.fromisoformat(today)
    start = end - dt.timedelta(days=DAYS - 1)
    picked = []
    for post in posts or []:
        if not isinstance(post, dict):
            continue
        try:
            date = dt.date.fromisoformat(str(post.get("date")))
        except ValueError:
            continue
        if start <= date <= end:
            picked.append(post)
    return sorted(picked, key=lambda post: post["date"], reverse=True)


def _de(field) -> str:
    if not isinstance(field, dict):
        return ""
    return field.get("de") or field.get("en") or ""


def _play_url(post: dict, cards: dict[str, str]) -> str:
    """The post's own deep link, else the card's play link, else the hub."""
    play = str(post.get("play") or "")
    if play.startswith("https://") or play.startswith("http://"):
        return play
    return cards.get(post.get("game"), HUB)


def _german_date(iso: str) -> str:
    """2026-12-12 -> 12.12.2026, like the news page. Unparsable dates stay as they are."""
    try:
        return dt.date.fromisoformat(str(iso)).strftime("%d.%m.%Y")
    except ValueError:
        return str(iso)


def _picture_html(post: dict, video: str, video_id: str | None) -> str:
    """The post's first image; without one, the video's thumbnail linking the video."""
    images = post.get("images") or []
    if images:
        url = htmllib.escape(f"{SITE}/{str(images[0]).lstrip('/')}", quote=True)
        return f'<img src="{url}" width="{IMAGE_WIDTH}" alt="" style="{STYLE["img"]}">'
    if not video_id:
        return ""
    thumb = htmllib.escape(THUMBNAIL.format(id=video_id), quote=True)
    return (f'<a href="{htmllib.escape(video, quote=True)}">'
            f'<img src="{thumb}" width="{IMAGE_WIDTH}" alt="{TEXT["video"]}" '
            f'style="{STYLE["img"]}"></a>')


def _post_html(post: dict, cards: dict[str, str], campaign: str | None = None) -> str:
    anchor = _tag(f"{SITE}/news/#{post.get('id', '')}", campaign)
    out = [f'<tr><td style="{STYLE["post"]}">']
    # A prototype says so in the heading, like the 🧪 Beta badge on the news page.
    suffix = htmllib.escape(BETA_SUFFIX) if post.get("beta") else ""
    out.append(f'<h2 style="{STYLE["h2"]}">'
               f'{escape_and_bold(_de(post.get("title")))}{suffix}</h2>')
    out.append(f'<p style="{STYLE["meta"]}">'
               f'{htmllib.escape(_german_date(post.get("date", "")))}</p>')
    for para in _de(post.get("text")).split("\n\n"):
        out.append(f'<p style="{STYLE["text"]}">{escape_and_bold(para)}</p>')
    video = str(post.get("video") or "")
    video_id = youtube_id(video)
    out.append(_picture_html(post, video, video_id))
    video_link = ""
    if video_id:
        video_link = (f'&nbsp;&nbsp;<a href="{htmllib.escape(video, quote=True)}" '
                      f'style="{STYLE["more"]}">{TEXT["video"]}</a>')
    out.append(
        f'<p style="{STYLE["text"]}">'
        f'<a href="{htmllib.escape(_tag(_play_url(post, cards), campaign), quote=True)}" '
        f'style="{STYLE["play"]}">{TEXT["play"]}</a>'
        f'{video_link}'
        f'&nbsp;&nbsp;<a href="{htmllib.escape(anchor, quote=True)}" '
        f'style="{STYLE["more"]}">{TEXT["more"]}</a></p>')
    out.append("</td></tr>")
    return "".join(out)


def digest_html(posts: list[dict], cards: dict[str, str] | None = None,
                campaign: str | None = None) -> str:
    """The whole German mail as one HTML document (tables and inline styles).

    With a campaign name, the links to the hub and the games carry UTM tags.
    """
    cards = card_links() if cards is None else cards
    body = "".join(_post_html(post, cards, campaign) for post in posts)
    hub = htmllib.escape(_tag(HUB, campaign), quote=True)
    return (
        '<!doctype html>\n<html lang="de"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{TEXT["heading"]}</title></head>'
        f'<body style="{STYLE["body"]}">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0"><tr><td align="center">'
        f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" '
        f'border="0" style="{STYLE["wrap"]}">'
        f'<tr><td><h1 style="{STYLE["h1"]}">{TEXT["heading"]}</h1>'
        f'<p style="{STYLE["intro"]}">{TEXT["intro"]}</p></td></tr>'
        f'{body}'
        f'<tr><td><p style="{STYLE["footer"]}">{TEXT["footer"]}<br>'
        f'<a href="{UNSUBSCRIBE}" style="{STYLE["more"]}">{TEXT["unsubscribe"]}</a>'
        f'&nbsp;·&nbsp;'
        f'<a href="{PRIVACY}" style="{STYLE["more"]}">{TEXT["privacy"]}</a><br>'
        f'<a href="{hub}" style="{STYLE["more"]}">freax.games</a></p></td></tr>'
        '</table></td></tr></table></body></html>'
    )


def subject(posts: list[dict]) -> str:
    if len(posts) == 1:
        return TEXT["subject_one"].format(title=_de(posts[0].get("title")).replace("**", ""))
    return TEXT["subject_many"].format(count=len(posts))


def campaign_payload(posts: list[dict], list_id: int, today: str) -> dict:
    return {
        "name": f"News {today}",
        "sender": dict(SENDER),
        "subject": subject(posts),
        "htmlContent": digest_html(posts, campaign=f"news-{today}"),
        "recipients": {"listIds": [list_id]},
    }


def _post_json(url: str, payload: dict | None, api_key: str) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload is not None else b"",
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        status = getattr(answer, "status", 200)
        body = answer.read()
    if status is not None and not 200 <= status < 300:
        raise urllib.error.HTTPError(url, status, "unexpected status", {}, None)
    try:
        return json.loads(body) if body else {}
    except ValueError:
        return {}


def send(payload: dict, api_key: str) -> int:
    """Create the campaign, send it now, return its Brevo id. Non-2xx raises."""
    campaign_id = _post_json(API, payload, api_key).get("id")
    if not isinstance(campaign_id, int):
        raise ValueError(f"Brevo returned no campaign id: {campaign_id!r}")
    _post_json(f"{API}/{campaign_id}/sendNow", None, api_key)
    return campaign_id


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--today", default=dt.date.today().isoformat(),
                        help="last day of the digest window (YYYY-MM-DD)")
    parser.add_argument("--posts", default=str(POSTS), help="the posts.json to read")
    parser.add_argument("--dry-run", action="store_true",
                        help="print subject and HTML instead of sending")
    args = parser.parse_args(argv)

    posts = json.loads(Path(args.posts).read_text())
    week = week_posts(posts if isinstance(posts, list) else [], args.today)
    if not week:
        print("no posts this week")
        return 0

    if args.dry_run:
        print(subject(week))
        print(digest_html(week))
        return 0

    api_key = os.environ.get("BREVO_API_KEY", "")
    list_id = os.environ.get("BREVO_LIST_ID", "")
    if not api_key:
        print("BREVO_API_KEY is not set", file=sys.stderr)
        return 1
    if not list_id.isdigit():
        print(f"BREVO_LIST_ID must be a number, got {list_id!r}", file=sys.stderr)
        return 1

    try:
        campaign_id = send(campaign_payload(week, int(list_id), args.today), api_key)
    except (urllib.error.URLError, OSError, ValueError) as error:
        print(f"Brevo refused the campaign: {error}", file=sys.stderr)
        return 1
    print(f"sent campaign {campaign_id} with {len(week)} post(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
