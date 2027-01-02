"""The hub's default "Popular" order and the search for the names of the originals."""
import re

import pytest

from tests.test_hub_beta_browser import ROOT, base_url, browser, page  # noqa: F401

TOP = ["Barrel Blast", "Tschau Sepp", "Rhyflitzer – Map Madness", "Stack Duel",
       "Cluck & Load", "Space Invaders", "Maze Muncher"]
SHOWN = ".hub__grid .card:not(.card--hidden)"


def titles(page):  # noqa: F811
    return [t.strip() for t in page.locator(f"{SHOWN} .card__title").all_text_contents()]


def test_ranks_are_unique_and_without_gaps():
    ranks = [int(n) for n in re.findall(r'data-popular="(\d+)"', (ROOT / "index.html").read_text())]
    assert sorted(ranks) == list(range(1, len(ranks) + 1)) and ranks


def test_popular_is_the_default_order(page):  # noqa: F811
    assert page.locator("#sort-select").input_value() == "popular"
    assert titles(page)[:len(TOP)] == TOP
    got = page.eval_on_selector_all(SHOWN, """els => els.map(e => ({
        rank: +e.dataset.popular || 0, added: e.dataset.added, beta: 'beta' in e.dataset}))""")
    ranked = [c["rank"] for c in got if c["rank"]]
    assert [c["rank"] for c in got][:len(ranked)] == list(range(1, len(ranked) + 1))
    rest = [c["added"] for c in got if not c["rank"] and not c["beta"]]
    assert rest == sorted(rest, reverse=True)
    betas = [c["beta"] for c in got]
    assert betas == sorted(betas)


def test_sort_can_be_switched_and_back(page):  # noqa: F811
    page.select_option("#sort-select", "newest")
    assert titles(page)[0] != TOP[0]
    page.select_option("#sort-select", "popular")
    assert titles(page)[:len(TOP)] == TOP


@pytest.mark.parametrize("word,game", [
    ("Tetris", "Stack Duel"), ("pac-man", "Maze Muncher"), ("pacman", "Maze Muncher"),
    ("Snake", "Nibbles"), ("scrabble", "WORTDUELL"), ("moorhuhn", "Cluck & Load"),
    ("Schiffe versenken", "Battleship Toys"), ("maze", "Maze Muncher"),
])
def test_search_finds_a_game_by_its_original(page, word, game):  # noqa: F811
    page.fill("#game-search", word)
    assert game in titles(page)


def test_search_without_a_match_shows_nothing(page):  # noqa: F811
    page.fill("#game-search", "qqqq")
    assert titles(page) == []
