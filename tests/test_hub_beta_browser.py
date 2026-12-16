"""Beta prototypes on the hub (#62): the card, its badge, Featured slot and short link.

Serves the repo root locally and drives the real page with Playwright, like
tests/test_short_links_browser.py.
"""
import functools
import http.server
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
POC_URL = "https://rhyflitzer.ch/poc/webgpu-zuerich/"
BETA_TITLE = "Rhyflitzer Zürich (Beta)"
BETA_NOTE = "WebGPU · Chrome/Edge recommended · no missions yet"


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


def test_beta_card_has_badge_note_and_play_link(page):
    card = page.locator(".hub__grid .card", has=page.locator(
        ".card__title", has_text=BETA_TITLE))
    assert card.count() == 1
    assert card.get_attribute("data-beta") == "true"
    assert card.locator(".badge--beta").inner_text().strip() == "🧪 Beta"
    assert card.locator(".card__note").inner_text().strip() == BETA_NOTE
    assert card.locator(".card__play").get_attribute("href") == POC_URL
    assert card.locator(".card__thumb").get_attribute("src") == \
        "assets/game-rhyflitzer-zuerich-icon.png"


def test_beta_card_is_fourth_in_featured(page):
    titles = page.locator("#featured .card .card__title").all_inner_texts()
    assert [t.strip() for t in titles] == [
        "Rhyflitzer – Map Madness", "Barrel Blast", "Tschau Sepp", BETA_TITLE]
    fourth = page.locator("#featured .card").nth(3)
    assert fourth.locator(".badge--beta").count() == 1


def test_rhyflitzer_card_links_the_prototype(page):
    card = page.locator(".hub__grid .card", has=page.locator(
        ".card__title", has_text="Rhyflitzer – Map Madness"))
    link = card.locator(".card__beta-link a")
    assert link.inner_text().strip() == "🧪 New: Zürich prototype →"
    assert link.get_attribute("href") == POC_URL


def test_short_link_stub_for_the_prototype():
    stub = ROOT / "rhyflitzer-zuerich" / "index.html"
    assert stub.exists()
    assert POC_URL in stub.read_text()
