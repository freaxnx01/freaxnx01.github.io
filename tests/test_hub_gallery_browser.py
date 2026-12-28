"""Hub gallery in the lightbox (#64): arrows, thumbnail strip, counter, videos.

Serves the repo root locally and drives the real page with Playwright, like
tests/test_hub_beta_browser.py. The video cases route gallery.json to a fixture
and assert that nothing is requested from YouTube before the click on play.
"""
import functools
import http.server
import json
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
ZUERICH = "Rhyflitzer Zürich (Beta)"
PLAIN = "Kit Racer"
FIRST_CAPTION = "Hovering over the Altstadt: the view reaches the Uetliberg"
POSTER = "gallery/rhyflitzer-zuerich/hover-altstadt.webp"
VIDEO_FIXTURE = {
    "rhyflitzer-zuerich": [
        {"type": "image", "src": "gallery/rhyflitzer-zuerich/limmatquai.webp",
         "caption": "Limmatquai on the Limmat"},
        {"type": "video", "youtube": "dQw4w9WgXcQ", "poster": POSTER,
         "caption": "Flight over Zürich"},
    ]
}


@pytest.fixture(scope="module")
def base_url():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}"
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            yield b
        finally:
            b.close()


@pytest.fixture
def page(browser, base_url):
    page = browser.new_page()
    page.goto(f"{base_url}/index.html")
    page.wait_for_selector(".hub__grid .card")
    yield page
    page.close()


def card(page, title, where=".hub__grid"):
    return page.locator(f"{where} .card", has=page.locator(".card__title", has_text=title))


def open_card(page, title, where=".hub__grid"):
    card(page, title, where).locator(".card__thumb").click()
    page.wait_for_selector("#lightbox.is-open")


def counter(page):
    return page.inner_text(".lightbox__counter").strip()


def test_gallery_card_opens_with_counter_strip_and_arrows(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, ZUERICH)
    assert counter(page) == "1 / 8"
    assert page.locator(".lightbox__strip .lightbox__thumb").count() == 8
    # The card's own screenshot is item 1.
    assert page.get_attribute(".lightbox__img", "src") == "assets/game-rhyflitzer-zuerich.png"
    assert page.inner_text(".lightbox__caption").strip() == ZUERICH

    page.locator(".lightbox__next").click()
    assert counter(page) == "2 / 8"
    assert page.inner_text(".lightbox__caption").strip() == FIRST_CAPTION
    assert "gallery/rhyflitzer-zuerich/hover-altstadt.webp" in \
        page.get_attribute(".lightbox__img", "src")


def test_arrows_do_not_wrap_around(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, ZUERICH)
    assert page.locator(".lightbox__prev").is_disabled()
    assert not page.locator(".lightbox__next").is_disabled()
    for _ in range(7):
        page.locator(".lightbox__next").click()
    assert counter(page) == "8 / 8"
    assert page.locator(".lightbox__next").is_disabled()
    assert not page.locator(".lightbox__prev").is_disabled()


def test_click_on_the_picture_advances_and_stops_at_the_end(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, ZUERICH)
    page.locator(".lightbox__img").click()
    assert counter(page) == "2 / 8"
    for _ in range(8):
        page.locator(".lightbox__img").click()
    assert counter(page) == "8 / 8"
    assert page.locator("#lightbox").evaluate("el => el.classList.contains('is-open')")


def test_self_hosted_video_uses_the_browser_player(browser, base_url):
    body = json.dumps({"rhyflitzer-zuerich": [
        {"type": "video", "src": "gallery/rhyflitzer-zuerich/clip.mp4",
         "poster": POSTER, "caption": "Clip"}]})
    page = with_gallery(browser, base_url, body)
    try:
        page.wait_for_selector(".hub__grid .card .card__gallery-count")
        open_card(page, ZUERICH)
        page.locator(".lightbox__img").click()
        video = page.locator("#lightbox video")
        assert video.count() == 1
        assert video.get_attribute("preload") == "none"
        assert page.locator(".lightbox__play").count() == 0
        page.locator(".lightbox__close").click()
        assert page.locator("#lightbox video").count() == 0
    finally:
        page.close()


def test_thumbnail_strip_jumps_to_an_item(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, ZUERICH)
    page.locator(".lightbox__strip .lightbox__thumb").nth(4).click()
    assert counter(page) == "5 / 8"
    assert page.get_attribute(".lightbox__strip .lightbox__thumb:nth-child(5)",
                             "aria-current") == "true"


def test_keyboard_moves_and_closes(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, ZUERICH)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert counter(page) == "3 / 8"
    page.keyboard.press("ArrowLeft")
    assert counter(page) == "2 / 8"
    page.keyboard.press("Escape")
    assert not page.locator("#lightbox").evaluate("el => el.classList.contains('is-open')")


def test_featured_copy_opens_the_same_gallery(page):
    page.wait_for_selector("#featured .card .card__gallery-count")
    open_card(page, ZUERICH, "#featured")
    assert counter(page) == "1 / 8"
    assert page.locator(".lightbox__strip .lightbox__thumb").count() == 8


def test_gallery_count_tag_on_card_and_featured_copy(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    for where in (".hub__grid", "#featured"):
        tag = card(page, ZUERICH, where).locator(".card__gallery-count")
        assert tag.count() == 1, where
        assert tag.inner_text().strip() == "🖼 8", where
    assert card(page, PLAIN).locator(".card__gallery-count").count() == 0


def test_card_without_gallery_opens_a_single_image(page):
    page.wait_for_selector(".hub__grid .card .card__gallery-count")
    open_card(page, PLAIN)
    assert page.locator(".lightbox__strip .lightbox__thumb").count() == 0
    assert page.locator(".lightbox__strip").is_hidden()
    assert page.locator(".lightbox__prev").is_hidden()
    assert page.locator(".lightbox__next").is_hidden()
    assert page.locator(".lightbox__counter").is_hidden()
    assert page.inner_text(".lightbox__caption").strip() == PLAIN


def with_gallery(browser, base_url, body, status=200, content_type="application/json"):
    """A page where gallery.json is replaced by the given body."""
    page = browser.new_page()
    page.route("**/gallery/gallery.json", lambda route: route.fulfill(
        status=status, content_type=content_type, body=body))
    page.goto(f"{base_url}/index.html")
    page.wait_for_selector(".hub__grid .card")
    return page


def test_video_item_loads_youtube_only_after_the_click(browser, base_url):
    page = with_gallery(browser, base_url, json.dumps(VIDEO_FIXTURE))
    page.route("**://*.youtube-nocookie.com/**", lambda route: route.fulfill(
        status=200, content_type="text/html", body="<html><body>embed</body></html>"))
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    try:
        page.wait_for_selector(".hub__grid .card .card__gallery-count")
        assert card(page, ZUERICH).locator(".card__gallery-count").inner_text().strip() == "🖼 3"
        open_card(page, ZUERICH)
        page.locator(".lightbox__next").click()
        page.locator(".lightbox__next").click()
        assert counter(page) == "3 / 3"
        assert page.locator(".lightbox__play").count() == 1
        assert page.locator("#lightbox iframe").count() == 0
        assert not [u for u in requests if "youtube" in u or "ytimg" in u], requests

        page.locator(".lightbox__play").click()
        frame = page.locator("#lightbox iframe")
        assert frame.count() == 1
        assert frame.get_attribute("src").startswith(
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")

        page.locator(".lightbox__prev").click()
        assert page.locator("#lightbox iframe").count() == 0
    finally:
        page.close()


def test_closing_a_video_item_removes_the_iframe(browser, base_url):
    page = with_gallery(browser, base_url, json.dumps(VIDEO_FIXTURE))
    page.route("**://*.youtube-nocookie.com/**", lambda route: route.fulfill(
        status=200, content_type="text/html", body="<html><body>embed</body></html>"))
    try:
        page.wait_for_selector(".hub__grid .card .card__gallery-count")
        open_card(page, ZUERICH)
        page.locator(".lightbox__strip .lightbox__thumb").nth(2).click()
        page.locator(".lightbox__play").click()
        assert page.locator("#lightbox iframe").count() == 1
        page.locator(".lightbox__close").click()
        assert page.locator("#lightbox iframe").count() == 0
    finally:
        page.close()


def test_own_clip_starts_with_the_big_button(browser, base_url):
    page = with_gallery(browser, base_url, json.dumps({"rhyflitzer-zuerich": [
        {"type": "video", "src": "gallery/halberdia/animals-north.mp4", "poster": POSTER,
         "caption": "Animals"}]}))
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    try:
        page.wait_for_selector(".hub__grid .card .card__gallery-count")
        open_card(page, ZUERICH)
        page.locator(".lightbox__next").click()
        assert not [u for u in requests if u.endswith(".mp4")], requests
        page.locator(".lightbox__play").click()
        page.wait_for_selector(".lightbox__play", state="detached")
        assert [u for u in requests if u.endswith(".mp4")], requests
    finally:
        page.close()


@pytest.mark.parametrize("body,status", [
    ("", 404),
    ("not json at all", 200),
    ('{"rhyflitzer-zuerich": [{"type": "image"}]}', 200),
])
def test_broken_gallery_json_leaves_every_card_working(browser, base_url, body, status):
    page = with_gallery(browser, base_url, body, status=status)
    try:
        for title in (ZUERICH, PLAIN):
            open_card(page, title)
            assert page.locator(".lightbox__strip .lightbox__thumb").count() == 0
            assert page.locator(".lightbox__prev").is_hidden()
            assert page.inner_text(".lightbox__caption").strip() == title
            assert page.get_attribute(".lightbox__img", "src")
            page.keyboard.press("Escape")
        assert page.locator(".card__gallery-count").count() == 0
    finally:
        page.close()
