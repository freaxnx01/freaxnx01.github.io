import pytest
from scripts.featured import cards, count_changes, set_featured

PAGE = """
      <article class="card" data-modes="solo" data-featured="2">
        <img class="card__thumb" src="assets/game-a-icon.png" alt="">
          <h2 class="card__title">A &amp; B</h2>
          <a class="card__play" href="https://a.freax.games/">Play</a>
      </article>
      <article class="card" data-modes="solo" data-beta="true">
        <img class="card__thumb" src="assets/b-icon.png" alt="">
          <h2 class="card__title">Bee</h2>
          <a class="card__play" href="https://rhyflitzer.ch/poc/bee/">Play</a>
      </article>
      <article class="card" data-modes="solo" data-featured="1">
        <img class="card__thumb" src="assets/game-c-icon.png" alt="">
          <h2 class="card__title">Sea</h2>
          <a class="card__play" href="https://c.freax.games/">Play</a>
      </article>
"""


def test_cards():
    a, b, c = cards(PAGE)
    assert (a["slug"], a["title"], a["repo"], a["featured"], a["beta"]) == ("a", "A & B", "game-a", 2, False)
    assert (b["slug"], b["repo"], b["featured"], b["beta"]) == ("b", "game-rhyflitzer", None, True)
    assert c["featured"] == 1


def test_set_featured_replaces_the_old_picks():
    out = set_featured(PAGE, ["b", "a"])
    assert {c["slug"]: c["featured"] for c in cards(out)} == {"a": 2, "b": 1, "c": None}
    assert set_featured(out, ["c", "a"]) == PAGE


@pytest.mark.parametrize("slugs", [[], ["a", "a"], ["a", "nope"], ["a", "b", "c", "d", "e"]])
def test_set_featured_refuses_bad_lists(slugs):
    with pytest.raises(ValueError):
        set_featured(PAGE, slugs)


def test_count_changes_uses_conventional_commits():
    heads = ["feat(x): one", "feat!: two", "fix: three", "docs: four", "features list", "Merge branch"]
    assert count_changes(heads) == (2, 1)
