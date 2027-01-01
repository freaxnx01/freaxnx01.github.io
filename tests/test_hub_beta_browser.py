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

from scripts.featured import cards

ROOT = Path(__file__).parent.parent
POC_URL = "https://rhyflitzer.ch/poc/webgpu-zuerich/"
BETA_TITLE = "Rhyflitzer Zürich (Beta)"
BETA_NOTE = "WebGPU · Chrome/Edge recommended · no missions yet"

RTS_URL = "https://halberdia.freax.games/"
RTS_NOTE = "German and English · against the computer or a friend"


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


def test_rts_beta_card_and_its_short_link(page):
    card = page.locator(".hub__grid .card", has=page.locator(
        ".card__title", has_text="Halberdia (Beta)"))
    assert card.count() == 1
    assert card.get_attribute("data-beta") == "true"
    assert card.locator(".badge--beta").inner_text().strip() == "🧪 Beta"
    assert card.locator(".card__note").inner_text().strip() == RTS_NOTE
    assert card.locator(".card__play").get_attribute("href") == RTS_URL
    # its old name still leads there
    for name in ("halberdia", "rts-poc"):
        assert RTS_URL in (ROOT / name / "index.html").read_text()
    # the pictures are really there
    thumb = card.locator(".card__thumb")
    thumb.scroll_into_view_if_needed()
    page.wait_for_function("e => e.complete && e.naturalWidth === 400", arg=thumb.element_handle())
    assert (ROOT / thumb.get_attribute("data-full")).exists()


def picks():
    """The marked cards of index.html in display order (they change, see the featured skill)."""
    marked = [c for c in cards((ROOT / "index.html").read_text()) if c["featured"]]
    return sorted(marked, key=lambda c: c["featured"])


def test_featured_shows_the_marked_cards_in_order(page):
    want = picks()
    assert [c["featured"] for c in want] == list(range(1, len(want) + 1)) and 1 <= len(want) <= 4
    shown = page.locator("#featured .card")
    assert [t.strip() for t in shown.locator(".card__title").all_inner_texts()] == [c["title"] for c in want]
    for n, c in enumerate(want):
        assert shown.nth(n).locator(".badge--beta").count() == int(c["beta"]), c["slug"]


@pytest.mark.skipif(len(picks()) != 4, reason="the 2x2 block is only for exactly four picks")
def test_four_featured_cards_form_a_two_by_two_grid(browser, base_url):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(f"{base_url}/index.html")
    page.wait_for_selector("#featured .card")
    cols = page.eval_on_selector(
        "#featured .featured__grid", "el => getComputedStyle(el).gridTemplateColumns")
    assert len(cols.split()) == 2, cols
    tops = page.eval_on_selector_all(
        "#featured .card", "els => els.map(e => Math.round(e.getBoundingClientRect().top))")
    assert tops[0] == tops[1] and tops[2] == tops[3] and tops[2] > tops[0], tops
    page.close()


def test_phone_featured_stays_one_swipeable_row(browser, base_url):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(f"{base_url}/index.html")
    page.wait_for_selector("#featured .card")
    tops = page.eval_on_selector_all(
        "#featured .card", "els => els.map(e => Math.round(e.getBoundingClientRect().top))")
    assert len(set(tops)) == 1, tops
    page.close()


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


def visible_titles(page):
    """Titles of the grid cards that are not hidden, in DOM order."""
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('.hub__grid .card'))
             .filter(c => !c.classList.contains('card--hidden'))
             .map(c => c.querySelector('.card__title').textContent.trim())""")


def beta_titles(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('.hub__grid .card[data-beta]'))
             .map(c => c.querySelector('.card__title').textContent.trim())""")


def set_sort(page, value):
    page.select_option("#sort-select", value)


def test_beta_filter_shows_only_beta_cards(page):
    beta_btn = page.locator('[data-filter="beta"]')
    assert beta_btn.inner_text().strip() == "🧪 Beta & Prototypes"
    # Sits right after the "Under construction" button.
    assert page.evaluate(
        """() => document.querySelector('[data-filter="wip"]').nextElementSibling
             .getAttribute('data-filter')""") == "beta"
    beta_btn.click()
    assert visible_titles(page) == beta_titles(page)
    assert page.locator("#featured").is_hidden()


def test_wip_filter_shows_no_beta_card(page):
    page.locator('[data-filter="wip"]').click()
    visible = visible_titles(page)
    assert visible, "the WIP filter still shows the games under construction"
    assert not set(visible) & set(beta_titles(page))


def test_beta_card_is_last_under_all_in_every_sort(page):
    for value in ("popular", "az", "newest"):
        set_sort(page, value)
        assert visible_titles(page)[-1] == BETA_TITLE, f"sort={value}"


def test_single_player_shows_beta_last(page):
    page.locator('[data-filter="solo"]').click()
    visible = visible_titles(page)
    assert BETA_TITLE in visible
    assert visible[-1] == BETA_TITLE


def test_random_never_picks_beta(browser, base_url):
    page = browser.new_page()
    page.add_init_script(
        "window.__opened = []; window.open = (url) => { window.__opened.push(url); };")
    page.goto(f"{base_url}/index.html")
    page.wait_for_selector(".hub__grid .card")
    try:
        for _ in range(40):
            page.locator("#random-game-btn").click()
        assert POC_URL not in page.evaluate("() => window.__opened")
        page.locator('[data-filter="beta"]').click()
        assert page.locator("#random-game-btn").is_disabled()
    finally:
        page.close()
