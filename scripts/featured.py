#!/usr/bin/env python3
"""The Featured row of the hub: figures to pick from, and setting the picks.

    direnv exec . python3 scripts/featured.py report [--days 14] [--no-visits]
    python3 scripts/featured.py set <slug> [<slug> ...]     # at most 4, in display order

`report` lists every card with the features and fixes merged in its repo and the visitors
Umami counted in that time, current picks marked with their number. It proposes nothing:
the choice is made by the maintainer (skill `featured`). Cards that share a repo
(Rhyflitzer and its Zürich prototype) show the same repo figures.
The slug is the x of `assets/game-x-icon.png`.
"""
import argparse
import concurrent.futures
import datetime as dt
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from hubsite import play_repo  # noqa: E402

PAGE = REPO / "index.html"
OWNER = "freaxnx01"
MAX_PICKS = 4
CARD_RE = re.compile(r'<article class="card"[^>]*>.*?</article>', re.DOTALL)
SLUG_RE = re.compile(r'src="assets/(?:game-)?([a-z0-9-]+)-icon\.png"')
FEATURED_RE = re.compile(r' data-featured="(\d+)"')


# ---------- pure part (tested) ----------

def cards(page):
    out = []
    for block in CARD_RE.findall(page):
        tag = block[:block.index(">") + 1]
        url = re.search(r'class="card__play" href="([^"]+)"', block)
        url = url.group(1) if url else ""
        pick = FEATURED_RE.search(tag)
        out.append({
            "slug": SLUG_RE.search(block).group(1),
            "title": html.unescape(re.search(r'card__title">([^<]*)<', block).group(1)),
            "url": url,
            "repo": "game-rhyflitzer" if url.startswith("https://rhyflitzer.ch/") else play_repo(block),
            "featured": int(pick.group(1)) if pick else None,
            "beta": 'data-beta="true"' in tag,
        })
    return out


def set_featured(page, slugs):
    known = {c["slug"] for c in cards(page)}
    if not 1 <= len(slugs) <= MAX_PICKS:
        raise ValueError(f"give 1 to {MAX_PICKS} slugs")
    if len(set(slugs)) != len(slugs):
        raise ValueError("a slug is listed twice")
    if unknown := [s for s in slugs if s not in known]:
        raise ValueError(f"no card for: {', '.join(unknown)}")

    def one(m):
        block = m.group(0)
        end = block.index(">")
        tag, rest = FEATURED_RE.sub("", block[:end]), block[end:]
        slug = SLUG_RE.search(block).group(1)
        if slug in slugs:
            tag += f' data-featured="{slugs.index(slug) + 1}"'
        return tag + rest

    return CARD_RE.sub(one, page)


def count_changes(headlines):
    def n(kind):
        return sum(bool(re.match(kind + r"(\([^)]*\))?!?:", h)) for h in headlines)
    return n("feat"), n("fix")


# ---------- GitHub and Umami ----------

def repo_changes(repo, since):
    """(features, fixes) on the default branch since `since`, None when unreadable."""
    res = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{OWNER}/{repo}/commits?since={since}T00:00:00Z&per_page=100",
         "--jq", '.[].commit.message | split("\\n")[0]'],
        capture_output=True, text=True, timeout=90)
    if res.returncode:
        print(f"warn: {repo}: {res.stderr.strip()[:200]}", file=sys.stderr)
        return None
    return count_changes(res.stdout.splitlines())


def visitors(days):
    """{hostname: visitors} from the self-hosted Umami."""
    import umami_rounds as um
    user, pw = um.credentials()
    token = um.api("/api/auth/login", body={"username": user, "password": pw})["token"]
    sites = um.api("/api/websites?pageSize=200", token)
    sites = sites.get("data", sites) if isinstance(sites, dict) else sites
    end = int(time.time() * 1000)
    q = urllib.parse.urlencode({"startAt": end - days * 86400_000, "endAt": end})

    def one(site):
        v = um.api(f"/api/websites/{site['id']}/stats?{q}", token)["visitors"]
        return site["domain"], v["value"] if isinstance(v, dict) else v

    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        return dict(ex.map(one, sites))


def report(days, with_visits):
    rows = cards(PAGE.read_text())
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    repos = sorted({r["repo"] for r in rows if r["repo"]})
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        changes = dict(zip(repos, ex.map(lambda r: repo_changes(r, since), repos)))
    seen = {}
    if with_visits:
        try:
            seen = visitors(days)
        except Exception as e:  # the repo figures are useful on their own
            print(f"warn: no Umami figures: {type(e).__name__}: {e}", file=sys.stderr)
    for r in rows:
        r["feat"], r["fix"] = changes.get(r["repo"]) or (None, None)
        r["visitors"] = seen.get(urllib.parse.urlsplit(r["url"]).hostname)
    rows.sort(key=lambda r: (-(r["feat"] or 0), -(r["visitors"] or 0), r["title"]))
    print(f"Since {since} ({days} days). visitors: '-' = not counted by Umami")
    print(f"{'now':>3} {'feat':>5} {'fix':>4} {'visitors':>8}  slug")
    for r in rows:
        cell = [str(x) if x is not None else "-" for x in (r["featured"], r["feat"], r["fix"], r["visitors"])]
        print(f"{cell[0]:>3} {cell[1]:>5} {cell[2]:>4} {cell[3]:>8}  {r['slug']}  ({r['title']})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--days", type=int, default=14)
    rep.add_argument("--no-visits", action="store_true")
    st = sub.add_parser("set")
    st.add_argument("slugs", nargs="+")
    args = ap.parse_args()
    if args.cmd == "report":
        report(args.days, not args.no_visits)
        return
    try:
        page = set_featured(PAGE.read_text(), args.slugs)
    except ValueError as e:
        sys.exit(f"error: {e}")
    PAGE.write_text(page)
    for c in sorted((c for c in cards(page) if c["featured"]), key=lambda c: c["featured"]):
        print(c["featured"], c["slug"], f"({c['title']})")


if __name__ == "__main__":
    main()
