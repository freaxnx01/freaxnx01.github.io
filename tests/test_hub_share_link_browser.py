"""Filters live in the hub's address, and the Copy link buttons copy that address."""
import pytest

from tests.test_hub_beta_browser import base_url, browser  # noqa: F401

SHOWN = ".hub__grid .card:not(.card--hidden)"


@pytest.fixture
def ctx(browser):  # noqa: F811
    c = browser.new_context(viewport={"width": 390, "height": 844},
                            permissions=["clipboard-read", "clipboard-write"])
    yield c
    c.close()


def open_hub(ctx, base_url, query=""):  # noqa: F811
    page = ctx.new_page()
    page.goto(f"{base_url}/{query}")
    page.wait_for_selector(SHOWN)
    return page


def query(page):
    return page.evaluate("location.search")


def shown(page):
    return page.locator(f"{SHOWN} .card__title").all_text_contents()


def test_mobile_link_opens_filtered(ctx, base_url):  # noqa: F811
    page = open_hub(ctx, base_url, "?mobile=1")
    assert page.locator("#mobile-toggle").get_attribute("aria-pressed") == "true"
    assert shown(page) and page.locator(f"{SHOWN}:not([data-mobile])").count() == 0
    assert page.locator("#featured").is_hidden()


def test_every_filter_survives_the_round_trip(ctx, base_url):  # noqa: F811
    page = open_hub(ctx, base_url)
    assert query(page) == ""
    page.click("#kids-toggle")
    page.click("#retro-toggle")
    page.click("#inspired-toggle")
    page.click('[data-filter="mp"]')
    page.click('[data-sub="p2p"]')
    page.click('[data-category="arcade"]')
    page.fill("#game-search", "pong")
    page.select_option("#sort-select", "newest")
    want = shown(page)
    assert [t.strip() for t in want] == ["Neon Pong"]
    other = open_hub(ctx, base_url, query(page))
    assert shown(other) == want and query(other) == query(page)
    assert other.locator("#sort-select").input_value() == "newest"
    assert other.locator("#filter-sub").is_visible()
    page.reload()
    assert shown(page) == want


def test_clearing_the_filters_clears_the_address(ctx, base_url):  # noqa: F811
    page = open_hub(ctx, base_url, "?mobile=1&mode=solo")
    page.click("#mobile-toggle")
    page.click('[data-filter="all"]')
    assert query(page) == ""


def test_unknown_values_are_ignored(ctx, base_url):  # noqa: F811
    plain = shown(open_hub(ctx, base_url))
    page = open_hub(ctx, base_url, "?mode=x%22%5D&genre=nope&sort=zz&mobile=0&utm_source=a")
    assert shown(page) == plain
    assert page.locator("#sort-select").input_value() == "popular"
    assert "utm_source=a" in query(page)


@pytest.mark.parametrize("n", [0, 1])
def test_copy_link(ctx, base_url, n):  # noqa: F811
    page = open_hub(ctx, base_url, "?utm_source=a")
    button = page.locator("[data-copy-link]").nth(n)
    button.click()
    page.wait_for_function("n => document.querySelectorAll('[data-copy-link]')[n].textContent.includes('Copied')", arg=n)
    assert page.evaluate("navigator.clipboard.readText()") == f"{base_url}/"
    page.click("#mobile-toggle")
    button.click()
    page.wait_for_function("async () => (await navigator.clipboard.readText()).includes('mobile=1')")
    assert page.evaluate("navigator.clipboard.readText()") == f"{base_url}/?mobile=1#all-games"


def test_copy_works_without_the_clipboard_api(ctx, base_url):  # noqa: F811
    ctx.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
    page = open_hub(ctx, base_url)
    page.evaluate("document.addEventListener('copy', () => { window.copied = String(document.activeElement.value); })")
    page.locator("[data-copy-link]").first.click()
    assert page.evaluate("window.copied") == f"{base_url}/"


def test_filtered_link_shows_the_games_at_once(ctx, base_url):  # noqa: F811
    page = open_hub(ctx, base_url, "?mobile=1#all-games")
    page.wait_for_selector("#news-strip:not([hidden])")
    page.wait_for_timeout(800)
    assert 0 <= page.locator("#all-games").bounding_box()["y"] < 300


def test_no_sideways_scroll_on_a_phone(ctx, base_url):  # noqa: F811
    page = open_hub(ctx, base_url)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
