"""The news page renders news/posts.json in both languages. Serves the repo locally."""
import functools
import http.server
import io
import json
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent

POSTS = [
    {
        "id": "2026-12-10-sepp-turnier",
        "date": "2026-12-10",
        "game": "tschau-sepp",
        "title": {"de": "Turnier im Tschau Sepp", "en": "Tournament in Tschau Sepp"},
        "text": {"de": "Jetzt mit **Turnier** über mehrere Runden.",
                 "en": "Now with a **tournament** over several rounds."},
        "video": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "play": "https://tschau-sepp.freax.games/?go=tournament",
    },
    {
        "id": "2026-12-01-geo-orte",
        "date": "2026-12-01",
        "game": "geography-quiz",
        "title": {"de": "Gleichnamige Orte", "en": "Places with the same name"},
        "text": {"de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?"},
    },
]


def many_posts(n):
    """n posts, newest first, long enough that /news/ needs scrolling."""
    return [
        {
            "id": f"2026-11-{30 - i:02d}-post-{i}",
            "date": f"2026-11-{30 - i:02d}",
            "game": "tschau-sepp",
            "title": {"de": f"Titel {i}", "en": f"Title {i}"},
            "text": {"de": "Text " * 40, "en": "Text " * 40},
        }
        for i in range(n)
    ]


@pytest.fixture(scope="module")
def base():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def open_news(browser, base, posts=POSTS, locale="de-CH", status=200, path="/news/",
              routes=()):
    """A page on /news/ with posts.json routed to a fixture (or an error status)."""
    page = browser.new_context(locale=locale).new_page()
    for pattern, handler in routes:
        page.route(pattern, handler)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    # Chromium logs the routed 404 itself; only unhandled script errors matter here.
    page.on("console", lambda m: errors.append(m.text)
            if m.type == "error" and "Failed to load resource" not in m.text else None)

    def handle(route):
        if status != 200:
            route.fulfill(status=status, content_type="text/plain", body="nope")
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(posts))

    page.route("**/news/posts.json", handle)
    page.goto(f"{base}{path}")
    return page, errors


def test_posts_render_newest_first(browser, base):
    page, errors = open_news(browser, base)
    page.wait_for_selector(".news-post")
    ids = page.eval_on_selector_all(".news-post", "els => els.map(e => e.id)")
    assert ids == [p["id"] for p in POSTS]
    assert errors == []


def test_german_locale_renders_german_and_english_toggle_persists(browser, base):
    page, _ = open_news(browser, base, locale="de-CH")
    page.wait_for_selector(".news-post")
    assert "Turnier im Tschau Sepp" in page.inner_text(".news-post")
    assert "Jetzt mit Turnier über mehrere Runden." in page.inner_text(".news-post")

    page.click("#news-lang-en")
    assert "Tournament in Tschau Sepp" in page.inner_text(".news-post")
    assert page.evaluate("() => localStorage.getItem('gg-news-lang')") == "en"

    page.reload()
    page.wait_for_selector(".news-post")
    assert "Tournament in Tschau Sepp" in page.inner_text(".news-post")
    page.close()


def test_video_is_a_link_with_thumbnail_and_no_iframe(browser, base):
    page, _ = open_news(browser, base)
    page.wait_for_selector(".news-post")
    assert page.locator("iframe").count() == 0
    thumb = page.locator(".news-post__video img")
    assert thumb.get_attribute("src") == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
    assert page.locator(".news-post__video a").get_attribute("href") == \
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    page.close()


def test_play_links_use_the_post_or_the_card(browser, base):
    page, _ = open_news(browser, base)
    page.wait_for_selector(".news-post")
    hrefs = page.eval_on_selector_all(".news-post__play", "els => els.map(e => e.href)")
    assert hrefs == ["https://tschau-sepp.freax.games/?go=tournament",
                     "https://geography-quiz.freax.games/"]
    page.close()


def test_anchor_scrolls_the_post_into_view(browser, base):
    posts = many_posts(12)
    target = posts[9]["id"]
    page, errors = open_news(browser, base, posts=posts, path=f"/news/#{target}")
    page.wait_for_selector(".news-post")
    page.wait_for_function(f"() => window.scrollY > 100", timeout=5000)
    top = page.evaluate(
        f"() => document.getElementById('{target}').getBoundingClientRect().top")
    assert -20 < top < 200, f"post {target} not scrolled into view (top={top})"
    assert errors == []
    page.close()


def test_fetch_failure_shows_message(browser, base):
    page, errors = open_news(browser, base, locale="en-US", status=404)
    page.wait_for_selector(".news-empty")
    assert page.inner_text(".news-empty").strip() == "No news available."
    assert page.locator(".news-post").count() == 0
    assert errors == []
    page.close()


def test_bad_json_shows_message_in_german(browser, base):
    page = browser.new_context(locale="de-CH").new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/news/posts.json",
               lambda r: r.fulfill(status=200, content_type="application/json", body="{nope"))
    page.goto(f"{base}/news/")
    page.wait_for_selector(".news-empty")
    assert page.inner_text(".news-empty").strip() == "Keine News verfügbar."
    assert errors == []
    page.close()


def test_feed_links_for_both_languages(browser, base):
    page, _ = open_news(browser, base)
    hrefs = page.eval_on_selector_all(
        'link[rel="alternate"][type="application/atom+xml"]', "els => els.map(e => e.href)")
    assert any(h.endswith("/news/feed.de.xml") for h in hrefs), hrefs
    assert any(h.endswith("/news/feed.en.xml") for h in hrefs), hrefs
    page.close()


def webp_bytes(width=320, height=200):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (width, height), (30, 40, 60)).save(buf, "WEBP")
    return buf.getvalue()


def test_image_opens_the_lightbox(browser, base):
    posts = [dict(POSTS[0], images=["news/img/test-fixture.webp"])]
    image = ("**/news/img/*.webp",
             lambda r: r.fulfill(status=200, content_type="image/webp", body=webp_bytes()))
    page, errors = open_news(browser, base, posts=posts, routes=[image])
    page.wait_for_selector(".news-post img[data-lightbox]")
    page.click(".news-post img[data-lightbox]")
    page.wait_for_selector("#lightbox.is-open")
    assert errors == []
    page.close()
