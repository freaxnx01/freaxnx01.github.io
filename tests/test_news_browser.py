"""The news page renders news/posts.json in both languages. Serves the repo locally."""
import datetime as dt
import functools
import http.server
import io
import json
import re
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


# --- Task 3: the hub strip and the NEW markers on the cards ---

PLAY_STUB = "<!doctype html><title>played</title>"
GAME_URLS = re.compile(r"https://(tschau-sepp|geography-quiz)\.freax\.games/.*")


def recent_posts():
    """Two posts young enough for the NEW marker whatever day the tests run."""
    today = dt.date.today()
    return [
        dict(POSTS[0], id="recent-sepp", date=(today - dt.timedelta(days=1)).isoformat()),
        dict(POSTS[1], id="recent-geo", date=(today - dt.timedelta(days=3)).isoformat()),
    ]


def news_context(browser, posts=POSTS, locale="en-US", status=200):
    """A context with posts.json routed to a fixture and the play links stubbed.
    Routes sit on the context so localStorage survives navigations."""
    ctx = browser.new_context(locale=locale)

    def handle(route):
        if status != 200:
            route.fulfill(status=status, content_type="text/plain", body="nope")
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(posts))

    ctx.route("**/news/posts.json", handle)
    ctx.route(GAME_URLS,
              lambda r: r.fulfill(status=200, content_type="text/html", body=PLAY_STUB))
    return ctx


def badge_texts(page):
    return page.eval_on_selector_all(
        ".hub__grid .card__news-badge", "els => els.map(e => e.innerText.trim())")


def test_hub_strip_shows_the_three_newest_posts(browser, base):
    ctx = news_context(browser, posts=many_posts(5))
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector("#news-strip .news-teaser")
    ids = page.eval_on_selector_all("#news-strip .news-teaser",
                                    "els => els.map(e => e.dataset.newsId)")
    assert ids == [p["id"] for p in many_posts(5)[:3]]
    assert page.inner_text("#news-strip [data-news-all]").strip() == "All news →"
    assert page.get_attribute("#news-strip [data-news-all]", "href") == "/news/"
    ctx.close()


def test_hub_strip_sits_above_featured(browser, base):
    ctx = news_context(browser, posts=many_posts(5))
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector("#news-strip .news-teaser")
    order = page.evaluate(
        "() => document.getElementById('news-strip')"
        ".compareDocumentPosition(document.getElementById('featured'))")
    assert order & 4, "the strip must come before the Featured row"
    ctx.close()


def test_hub_strip_stays_visible_while_a_search_is_active(browser, base):
    ctx = news_context(browser, posts=many_posts(5))
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector("#news-strip .news-teaser")
    page.fill("#game-search", "pong")
    page.wait_for_selector("#featured", state="hidden")
    assert page.is_visible("#news-strip"), "a search must not hide the news strip"
    ctx.close()


@pytest.mark.parametrize("posts,status", [([], 200), (POSTS, 404)])
def test_hub_strip_hidden_without_posts(browser, base, posts, status):
    ctx = news_context(browser, posts=posts, status=status)
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector(".card")
    page.wait_for_timeout(500)
    assert page.is_hidden("#news-strip")
    assert badge_texts(page) == []
    ctx.close()


def test_card_news_badge_until_the_play_link_is_clicked(browser, base):
    ctx = news_context(browser, posts=recent_posts())
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector(".hub__grid .card__news-badge")
    assert sorted(badge_texts(page)) == ["NEW", "NEW"]
    games = page.eval_on_selector_all(
        ".hub__grid .card:has(.card__news-badge) .card__play", "els => els.map(e => e.href)")
    assert sorted(games) == ["https://geography-quiz.freax.games/",
                             "https://tschau-sepp.freax.games/"]

    page.reload()
    page.wait_for_selector(".hub__grid .card__news-badge")
    assert sorted(badge_texts(page)) == ["NEW", "NEW"], "the marker survives a plain visit"

    with page.expect_popup():
        page.click(".hub__grid a.card__play[href^='https://tschau-sepp']")
    page.wait_for_selector(".hub__grid .card:has(a.card__play[href^='https://tschau-sepp']) "
                           ".card__news-badge", state="detached")

    page.reload()
    page.wait_for_selector(".hub__grid .card__news-badge")
    assert badge_texts(page) == ["NEW"], "only the unread game keeps its marker"
    ctx.close()


def test_card_news_badge_gone_after_reading_the_news_page(browser, base):
    ctx = news_context(browser, posts=recent_posts())
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector(".hub__grid .card__news-badge")

    page.goto(f"{base}/news/")
    page.wait_for_selector(".news-post")
    page.wait_for_function(
        "() => (JSON.parse(localStorage.getItem('gg-news-seen') || '[]')).length === 2",
        timeout=5000)

    page.goto(f"{base}/")
    page.wait_for_selector("#news-strip .news-teaser")
    assert badge_texts(page) == []
    ctx.close()


def test_card_news_badge_is_german_in_a_german_locale(browser, base):
    ctx = news_context(browser, posts=recent_posts(), locale="de-CH")
    page = ctx.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector(".hub__grid .card__news-badge")
    assert sorted(badge_texts(page)) == ["NEU", "NEU"]
    assert page.inner_text("#news-strip [data-news-all]").strip() == "Alle News →"
    ctx.close()


def test_hub_header_links_to_the_news_page_and_the_feeds(browser, base):
    page = browser.new_page()
    page.goto(f"{base}/")
    assert page.get_attribute(".hub__news", "href") == "/news/"
    hrefs = page.eval_on_selector_all(
        'link[rel="alternate"][type="application/atom+xml"]', "els => els.map(e => e.href)")
    assert any(h.endswith("/news/feed.de.xml") for h in hrefs), hrefs
    assert any(h.endswith("/news/feed.en.xml") for h in hrefs), hrefs
    page.close()


# --- Task 7: newsletter sign-up box and the privacy page ---

FORM_CONSTANT = re.compile(r'NEWSLETTER_FORM = "[^"]*"')


def news_js_with_form(url):
    """news.js as served, with NEWSLETTER_FORM set to url ("" = no form yet)."""
    source = (ROOT / "news" / "news.js").read_text()
    assert FORM_CONSTANT.search(source), "news.js must keep the NEWSLETTER_FORM constant"
    return FORM_CONSTANT.sub(f'NEWSLETTER_FORM = "{url}"', source)


def serve_news_js(source):
    return ("**/news/news.js", lambda r: r.fulfill(
        status=200, content_type="text/javascript", body=source))


def test_newsletter_box_hidden_while_no_form_url_is_set(browser, base):
    page, errors = open_news(browser, base, routes=[serve_news_js(news_js_with_form(""))])
    page.wait_for_selector(".news-post")
    assert page.locator("#news-newsletter").count() == 1, "the box is in the markup"
    assert page.is_hidden("#news-newsletter"), \
        "without NEWSLETTER_FORM the sign-up box stays hidden"
    assert page.locator("#news-newsletter iframe").count() == 0
    assert page.is_hidden("[data-news-mail-jump]"), "no header link to a hidden box"
    assert errors == []
    page.close()


def test_newsletter_box_shows_the_form_once_the_url_is_set(browser, base):
    """The maintainer only fills NEWSLETTER_FORM in; nothing else changes."""
    form = "https://example.test/brevo-form"
    routes = [
        serve_news_js(news_js_with_form(form)),
        (f"{form}*", lambda r: r.fulfill(
            status=200, content_type="text/html", body="<!doctype html><title>form</title>")),
    ]
    page, errors = open_news(browser, base, locale="de-CH", routes=routes)
    page.wait_for_selector("#news-newsletter iframe")
    frame = page.locator("#news-newsletter iframe")
    assert frame.get_attribute("src") == form
    assert frame.get_attribute("loading") == "lazy"
    assert frame.get_attribute("title")
    assert page.get_attribute("#news-newsletter a[href='/privacy/']", "href") == "/privacy/"
    jump = page.locator("[data-news-mail-jump]")
    assert jump.is_visible(), "the header links down to the sign-up box"
    assert jump.get_attribute("href") == "#news-newsletter"
    assert "Newsletter" in jump.inner_text()
    assert errors == []
    page.close()


def test_hub_footer_links_the_privacy_page(browser, base):
    page = browser.new_page()
    page.goto(f"{base}/")
    page.wait_for_selector(".hub__footer")
    assert page.get_attribute(".hub__footer a[href='/privacy/']", "href") == "/privacy/"
    assert "Privacy" in page.inner_text(".hub__footer")
    page.close()


def test_privacy_page_names_the_processors_in_both_languages(browser, base):
    page = browser.new_page()
    page.goto(f"{base}/privacy/")
    de = page.inner_text("#privacy-de")
    en = page.inner_text("#privacy-en")
    assert page.get_attribute("#privacy-de", "lang") == "de"
    assert page.get_attribute("#privacy-en", "lang") == "en"
    for text in (de, en):
        assert "Brevo" in text
        assert "ntfy" not in text, "ntfy is no news channel any more"
        assert "news@freax.games" in text or "freax.games" in text
    assert "Frankreich" in de and "France" in en
    assert "Double-Opt-in" in de or "Double Opt-in" in de
    assert page.get_attribute(".news-links a[href='/']", "href") == "/"
    # Gallery videos (#64): YouTube is named and loads only after a click.
    for text in (de, en):
        assert "YouTube" in text
        assert "youtube-nocookie.com" in text
    assert "erst" in de and "Klick" in de
    assert "only after" in en
    page.close()
