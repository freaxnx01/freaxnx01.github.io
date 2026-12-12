"""Tests for scripts/news_candidates.py — changelog entries worth a news post. No network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import news_candidates as nc  # noqa: E402

ROOT = Path(__file__).parent.parent

# Keep a Changelog, dated versions, English only — how most games look today.
OLD_STYLE = """# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- Pause menu with a restart button

## [1.3.0] - 2026-11-20

### Added
- New track "Hochrhein" with the wooden bridge
- Ghost replay of your best lap

### Fixed
- Camera jitter in tunnels

## [1.2.0] - 2026-09-01

### Added
- Time trial mode

### Changed
- Slower steering at low speed
"""

# The release-notes style of ai-instructions #69: German entries with an `- en:` line.
BILINGUAL = """# Changelog

## [Unreleased]

### Added
- Flugzeug zum Abheben am Flugplatz
  - en: Plane to take off with at the airfield

## [0.4.0] - 2026-12-05 14:30

### Added
- Neuer Modus „Gleichnamige Orte“
  - en: New mode "Places with the same name"
  - img: docs/release-notes/0.4.0-same-places.webp
- Tastenkürzel M für die Karte
  - en: Keyboard shortcut M for the map

### Changed
- Rundenzeit von 60 auf 90 Sekunden erhöht
  - en: Round time raised from 60 to 90 seconds

## [0.3.0] - 2026-10-02 09:12

### Added
- Heli zum Fliegen
  - en: Heli to fly
"""


def texts(entries):
    return [e["text"] for e in entries]


def test_old_style_takes_unreleased_and_versions_after_since():
    entries = nc.entries_since(OLD_STYLE, "2026-10-01")
    assert texts(entries) == [
        "Pause menu with a restart button",
        'New track "Hochrhein" with the wooden bridge',
        "Ghost replay of your best lap",
        "Camera jitter in tunnels",
    ]
    assert [e["section"] for e in entries] == ["Added", "Added", "Added", "Fixed"]
    assert [e["date"] for e in entries] == [None, "2026-11-20", "2026-11-20", "2026-11-20"]


def test_entries_before_since_are_excluded():
    assert "Time trial mode" not in texts(nc.entries_since(OLD_STYLE, "2026-10-01"))
    assert "Time trial mode" in texts(nc.entries_since(OLD_STYLE, "2026-01-01"))
    assert "New track \"Hochrhein\" with the wooden bridge" not in \
        texts(nc.entries_since(OLD_STYLE, "2026-11-20")), "since is exclusive"


def test_unreleased_is_always_included():
    entries = nc.entries_since(OLD_STYLE, "2099-01-01")
    assert texts(entries) == ["Pause menu with a restart button"]
    assert entries[0]["date"] is None


def test_bilingual_entries_keep_both_languages():
    entries = nc.entries_since(BILINGUAL, "2026-11-01")
    assert texts(entries) == [
        "Flugzeug zum Abheben am Flugplatz",
        "Neuer Modus „Gleichnamige Orte“",
        "Tastenkürzel M für die Karte",
        "Rundenzeit von 60 auf 90 Sekunden erhöht",
    ]
    assert entries[1]["text_de"] == "Neuer Modus „Gleichnamige Orte“"
    assert entries[1]["text_en"] == 'New mode "Places with the same name"'
    assert entries[1]["section"] == "Added"
    assert entries[1]["date"] == "2026-12-05", "a timestamped version keeps only the day"
    assert entries[3]["section"] == "Changed"
    assert "Heli zum Fliegen" not in texts(entries)


def test_monolingual_entries_have_no_language_fields():
    entry = nc.entries_since(OLD_STYLE, "2026-10-01")[0]
    assert "text_en" not in entry and "text_de" not in entry


def test_sub_bullets_other_than_en_are_not_entries():
    assert "docs/release-notes/0.4.0-same-places.webp" not in \
        " ".join(texts(nc.entries_since(BILINGUAL, "2026-11-01")))


def test_empty_or_broken_changelog_gives_no_entries():
    assert nc.entries_since("", "2026-01-01") == []
    assert nc.entries_since("# Changelog\n\nnothing here\n", "2026-01-01") == []


def test_added_comes_first_when_grouping():
    grouped = nc.by_section(nc.entries_since(OLD_STYLE, "2026-01-01"))
    assert list(grouped) == ["Added", "Fixed", "Changed"]
    assert len(grouped["Added"]) == 4


def test_card_repos_covers_the_hub_and_names_the_repos():
    repos = nc.card_repos((ROOT / "index.html").read_text())
    assert repos["tschau-sepp"] == "game-tschau-sepp"
    assert repos["rhyflitzer"] == "game-rhyflitzer", "its own domain still means game-<slug>"
    assert len(repos) > 20


def test_since_for_a_game_is_the_date_of_its_newest_post():
    posts = [
        {"id": "b", "date": "2026-12-10", "game": "tschau-sepp"},
        {"id": "a", "date": "2026-12-01", "game": "tschau-sepp"},
        {"id": "h", "date": "2026-11-01", "game": "hub"},
    ]
    assert nc.since_for("tschau-sepp", posts, "2026-10-01") == "2026-12-10"
    assert nc.since_for("neon-pong", posts, "2026-10-01") == "2026-10-01"
    assert nc.since_for("tschau-sepp", [], "2026-10-01") == "2026-10-01"
