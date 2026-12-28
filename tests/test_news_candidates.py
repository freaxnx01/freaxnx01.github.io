"""Tests for scripts/news_candidates.py — changelog entries worth a news post. No network."""
import json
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


def test_card_sources_data_changelog_overrides_repo_and_path():
    sources = nc.card_sources((ROOT / "index.html").read_text())
    zurich = sources["rhyflitzer-zuerich"]
    assert zurich["repo"] == "game-rhyflitzer"
    assert zurich["path"] == "poc/webgpu-zuerich/CHANGELOG.md"
    assert zurich["beta"] is True
    assert sources["rhyflitzer"]["path"] == "CHANGELOG.md", \
        "the root changelog belongs to the main card only"


def test_card_sources_default_is_root_changelog():
    sources = nc.card_sources((ROOT / "index.html").read_text())
    assert sources["tschau-sepp"] == {"repo": "game-tschau-sepp",
                                      "path": "CHANGELOG.md", "beta": False}
    assert len(sources) > 20


def test_entry_hash_is_short_and_depends_on_game_and_text():
    first = nc.entry_hash("rhyflitzer", "Plane at the airfield")
    assert len(first) == 12 and first.isalnum()
    assert first == nc.entry_hash("rhyflitzer", "Plane at the airfield")
    assert first != nc.entry_hash("halberdia", "Plane at the airfield")
    assert first != nc.entry_hash("rhyflitzer", "Plane at the airfield!")


def test_load_state_of_a_missing_file_is_empty(tmp_path):
    assert nc.load_state(tmp_path / "nope.json") == {"last_run": None, "seen": {}}


def test_load_state_reads_last_run_and_seen(tmp_path):
    path = tmp_path / "auto-state.json"
    path.write_text(json.dumps({"last_run": "2026-12-20", "seen": {"abc123abc123": "2026-12-20"}}))
    assert nc.load_state(path) == {"last_run": "2026-12-20",
                                   "seen": {"abc123abc123": "2026-12-20"}}


def test_load_state_of_a_broken_file_is_empty(tmp_path):
    path = tmp_path / "auto-state.json"
    path.write_text("{not json")
    assert nc.load_state(path) == {"last_run": None, "seen": {}}


def one_game(monkeypatch, changelog_md, slug="tschau-sepp"):
    """Pretend the hub has one card, serving `changelog_md`."""
    monkeypatch.setattr(nc, "card_sources", lambda page: {
        slug: {"repo": f"game-{slug}", "path": "CHANGELOG.md", "beta": True}})
    monkeypatch.setattr(nc, "changelog", lambda repo, path="CHANGELOG.md": changelog_md)


def run_json(capsys, *argv):
    assert nc.main(list(argv)) == 0
    return json.loads(capsys.readouterr().out)


def test_since_last_run_uses_state_date(tmp_path, monkeypatch, capsys):
    one_game(monkeypatch, OLD_STYLE)
    state = tmp_path / "auto-state.json"
    state.write_text(json.dumps({"last_run": "2026-11-20", "seen": {}}))
    found = run_json(capsys, "--json", "--since-last-run", "--today", "2026-12-28",
                     "--state", str(state))
    assert found["tschau-sepp"]["since"] == "2026-11-20"
    assert found["tschau-sepp"]["beta"] is True
    assert texts(found["tschau-sepp"]["entries"]) == ["Pause menu with a restart button"], \
        "the 1.3.0 entries are not newer than the last run"


def test_since_last_run_first_run_is_14_days(tmp_path, monkeypatch, capsys):
    one_game(monkeypatch, OLD_STYLE)
    found = run_json(capsys, "--json", "--since-last-run", "--today", "2026-11-30",
                     "--state", str(tmp_path / "nope.json"))
    assert found["tschau-sepp"]["since"] == "2026-11-16"
    assert 'New track "Hochrhein" with the wooden bridge' in texts(
        found["tschau-sepp"]["entries"])


def test_seen_hash_is_dropped(tmp_path, monkeypatch, capsys):
    one_game(monkeypatch, OLD_STYLE)
    state = tmp_path / "auto-state.json"
    state.write_text(json.dumps({
        "last_run": "2026-11-20",
        "seen": {nc.entry_hash("tschau-sepp", "Pause menu with a restart button"): "2026-12-21"},
    }))
    found = run_json(capsys, "--json", "--since-last-run", "--today", "2026-12-28",
                     "--state", str(state))
    assert found == {}, "the only entry was offered before"


def test_every_entry_carries_its_hash(tmp_path, monkeypatch, capsys):
    one_game(monkeypatch, OLD_STYLE)
    found = run_json(capsys, "--json", "--since-last-run", "--today", "2026-12-28",
                     "--state", str(tmp_path / "nope.json"))
    entry = found["tschau-sepp"]["entries"][0]
    assert entry["hash"] == nc.entry_hash("tschau-sepp", entry["text"])


def test_entries_capped_at_40_added_first(tmp_path, monkeypatch, capsys):
    many = ["# Changelog", "", "## [Unreleased]", "", "### Fixed"]
    many += [f"- Fix number {i}" for i in range(10)]
    many += ["", "### Added"]
    many += [f"- Feature number {i}" for i in range(50)]
    one_game(monkeypatch, "\n".join(many))
    found = run_json(capsys, "--json", "--since-last-run", "--today", "2026-12-28",
                     "--state", str(tmp_path / "nope.json"))
    entries = found["tschau-sepp"]["entries"]
    assert len(entries) == 40
    assert {e["section"] for e in entries} == {"Added"}


def test_since_for_a_game_is_the_date_of_its_newest_post():
    posts = [
        {"id": "b", "date": "2026-12-10", "game": "tschau-sepp"},
        {"id": "a", "date": "2026-12-01", "game": "tschau-sepp"},
        {"id": "h", "date": "2026-11-01", "game": "hub"},
    ]
    assert nc.since_for("tschau-sepp", posts, "2026-10-01") == "2026-12-10"
    assert nc.since_for("neon-pong", posts, "2026-10-01") == "2026-10-01"
    assert nc.since_for("tschau-sepp", [], "2026-10-01") == "2026-10-01"


def test_usable_images_lists_gallery_images_under_the_size_limit(tmp_path):
    (tmp_path / "gallery" / "g").mkdir(parents=True)
    (tmp_path / "assets").mkdir()
    (tmp_path / "gallery" / "g" / "small.webp").write_bytes(b"x" * 1000)
    (tmp_path / "gallery" / "g" / "big.webp").write_bytes(b"x" * 500_000)
    (tmp_path / "assets" / "game-g-icon.png").write_bytes(b"x" * 1000)
    gallery = {"g": [
        {"type": "image", "src": "gallery/g/small.webp", "caption": "Start"},
        {"type": "image", "src": "gallery/g/big.webp"},
        {"type": "image", "src": "gallery/g/missing.webp"},
        {"type": "video", "youtube": "abc"},
    ]}
    images = nc.usable_images("g", gallery, root=tmp_path)
    assert images == [
        {"path": "gallery/g/small.webp", "caption": "Start"},
        {"path": "assets/game-g-icon.png", "caption": ""},
    ]


def test_usable_images_of_an_unknown_slug_is_empty(tmp_path):
    assert nc.usable_images("nope", {}, root=tmp_path) == []
