"""Tests for scripts/build_news.py: post validation and the Atom feeds."""
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_news import atom, card_slugs, load_posts, validate  # noqa: E402

ATOM = "{http://www.w3.org/2005/Atom}"
SLUGS = {"geography-quiz", "barrel-shooter"}


def post(**over):
    p = {
        "id": "2026-12-12-geo-gleiche-orte",
        "date": "2026-12-12",
        "game": "geography-quiz",
        "title": {"de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?"},
        "text": {"de": "Neuer **Modus** im Geo-Quiz.", "en": "New **mode** in the Geo Quiz."},
    }
    p.update(over)
    return p


def webp(root, rel="news/img/2026-12-12-geo-gleiche-orte.webp", width=640):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (width, 400), (12, 16, 22)).save(path, "WEBP")
    return rel


def test_valid_post_passes(tmp_path):
    full = post(
        images=[webp(tmp_path)],
        video="https://www.youtube.com/watch?v=abc12345678",
        play="https://geography-quiz.freax.games/?go=same-places",
    )
    assert validate([full], SLUGS, tmp_path) == []


def test_hub_is_a_valid_game(tmp_path):
    assert validate([post(game="hub")], SLUGS, tmp_path) == []


ERROR_CASES = {
    "duplicate_id": ([post(), post()], "2026-12-12-geo-gleiche-orte"),
    "bad_date": ([post(id="2026-13-45-x", date="2026-13-45")], "2026-13-45-x"),
    "id_without_date": ([post(id="geo-gleiche-orte")], "geo-gleiche-orte"),
    "missing_title_en": ([post(title={"de": "Nur Deutsch"})], "2026-12-12-geo-gleiche-orte"),
    "missing_text_de": ([post(text={"en": "English only"})], "2026-12-12-geo-gleiche-orte"),
    "unknown_game": ([post(game="no-such-game")], "2026-12-12-geo-gleiche-orte"),
    "four_images": ([post(images=[f"news/img/a{i}.webp" for i in range(4)])],
                    "2026-12-12-geo-gleiche-orte"),
    "image_outside_dir": ([post(images=["assets/game-x-icon.webp"])],
                          "2026-12-12-geo-gleiche-orte"),
    "image_not_webp": ([post(images=["news/img/a.png"])], "2026-12-12-geo-gleiche-orte"),
    "image_missing_file": ([post(images=["news/img/nope.webp"])],
                           "2026-12-12-geo-gleiche-orte"),
    "no_youtube_video": ([post(video="https://vimeo.com/12345")],
                         "2026-12-12-geo-gleiche-orte"),
    "not_newest_first": ([post(id="2026-12-01-older", date="2026-12-01"),
                          post(id="2026-12-12-newer", date="2026-12-12")], "2026-12-12-newer"),
}


@pytest.mark.parametrize("case", sorted(ERROR_CASES))
def test_errors(case, tmp_path):
    posts, pid = ERROR_CASES[case]
    errors = validate(posts, SLUGS, tmp_path)
    assert len(errors) == 1, errors
    assert pid in errors[0]


def test_image_too_big(tmp_path):
    errors = validate([post(images=[webp(tmp_path, width=1300)])], SLUGS, tmp_path)
    assert len(errors) == 1
    assert "1300" in errors[0]


def test_image_too_heavy(tmp_path, monkeypatch):
    rel = webp(tmp_path)
    monkeypatch.setattr("build_news.MAX_IMAGE_BYTES", 1)
    errors = validate([post(images=[rel])], SLUGS, tmp_path)
    assert len(errors) == 1
    assert "KB" in errors[0]


def test_atom_de(tmp_path):
    posts = [
        post(images=[webp(tmp_path)], play="https://geography-quiz.freax.games/?go=same-places"),
        post(id="2026-12-01-barrel-tools", date="2026-12-01", game="barrel-shooter",
             title={"de": "Neue Werkzeuge", "en": "New tools"},
             text={"de": "Kiste & Hammer.", "en": "Crate & hammer."}),
    ]
    root = ET.fromstring(atom(posts, "de"))
    assert root.tag == f"{ATOM}feed"
    entries = root.findall(f"{ATOM}entry")
    assert len(entries) == 2
    first = entries[0]
    assert first.findtext(f"{ATOM}id") == "tag:freax.games,2026:news/2026-12-12-geo-gleiche-orte"
    assert first.findtext(f"{ATOM}title") == "Buchs, Buchs oder Buchs?"
    link = first.find(f"{ATOM}link")
    assert link.get("href") == "https://freax.games/news/#2026-12-12-geo-gleiche-orte"
    content = first.find(f"{ATOM}content")
    assert content.get("type") == "html"
    assert '<img src="https://freax.games/news/img/2026-12-12-geo-gleiche-orte.webp"' in content.text
    assert "<strong>Modus</strong>" in content.text
    assert root.findtext(f"{ATOM}title").startswith("freax.games")


def test_atom_en_uses_english_titles(tmp_path):
    root = ET.fromstring(atom([post()], "en"))
    entry = root.find(f"{ATOM}entry")
    assert entry.findtext(f"{ATOM}title") == "Buchs, Buchs or Buchs?"
    assert "New <strong>mode</strong>" in entry.find(f"{ATOM}content").text


def test_atom_keeps_only_the_last_20_posts():
    posts = [post(id=f"2026-11-{30 - i:02d}-p{i}", date=f"2026-11-{30 - i:02d}")
             for i in range(25)]
    root = ET.fromstring(atom(posts, "de"))
    assert len(root.findall(f"{ATOM}entry")) == 20


def test_atom_without_posts_is_valid():
    root = ET.fromstring(atom([], "de"))
    assert root.findall(f"{ATOM}entry") == []


def test_escaped_text_is_not_markup():
    root = ET.fromstring(atom([post(text={"de": "<script>x</script>", "en": "x"})], "de"))
    content = root.find(f"{ATOM}entry").find(f"{ATOM}content")
    assert "&lt;script&gt;" in content.text
    assert "<script>" not in content.text


def test_card_slugs_reads_the_hub_index():
    slugs = card_slugs((ROOT / "index.html").read_text())
    assert "tschau-sepp" in slugs
    assert "rhyflitzer" in slugs


def test_load_posts_reads_the_repo_file():
    assert isinstance(load_posts(ROOT / "news" / "posts.json"), list)


def test_committed_feeds_in_sync():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_news.py"), "--check"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
