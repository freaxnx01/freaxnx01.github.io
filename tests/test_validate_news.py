"""Tests for scripts/validate_news.py — the guard between the autopilot and master.

No network: every play-link check runs through a stubbed `fetch`.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import validate_news as vn  # noqa: E402

RUN_DATE = "2026-12-28"
SLUGS = {"geography-quiz", "barrel-shooter", "rhyflitzer-zuerich"}

OLD = [{
    "id": "2026-12-12-geo-gleiche-orte",
    "date": "2026-12-12",
    "game": "geography-quiz",
    "title": {"de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?"},
    "text": {"de": "Neuer Modus im Geo-Quiz.", "en": "New mode in the Geo Quiz."},
}]


def post(**over):
    p = {
        "id": f"{RUN_DATE}-geo-neue-karte",
        "date": RUN_DATE,
        "game": "geography-quiz",
        "title": {"de": "Eine neue Karte", "en": "A new map"},
        "text": {"de": "Im Geo-Quiz gibt es eine neue Karte für Dich.",
                 "en": "The Geo Quiz has a new map for you."},
        "play": "https://geography-quiz.freax.games/",
    }
    p.update(over)
    return p


def ok(_url):
    return 200


def statuses(*codes):
    """A fetch stub that answers with `codes` in order, repeating the last one."""
    left = list(codes)

    def fetch(_url):
        return left.pop(0) if len(left) > 1 else left[0]
    return fetch


def check(new, old=None, fetch=ok, run_date=RUN_DATE):
    return vn.check(OLD if old is None else old, new, run_date, SLUGS, fetch=fetch)


# --- the happy path ---

def test_valid_new_post_passes():
    assert check([post()] + OLD) == []


def test_no_new_post_passes():
    assert check(list(OLD)) == []


def test_beta_post_passes():
    assert check([post(beta=True, game="rhyflitzer-zuerich",
                       id=f"{RUN_DATE}-zuerich-zoo",
                       play="https://rhyflitzer.ch/poc/webgpu-zuerich/")] + OLD) == []


# --- existing posts are untouchable ---

def test_existing_post_changed_fails():
    changed = json.loads(json.dumps(OLD))
    changed[0]["text"]["de"] = "Etwas ganz anderes."
    errors = check(changed)
    assert any("changed" in e and OLD[0]["id"] in e for e in errors), errors


def test_existing_post_removed_fails():
    errors = check([post()])
    assert any("removed" in e and OLD[0]["id"] in e for e in errors), errors


# --- how many, and for which game ---

def test_four_new_posts_fail():
    new = [post(id=f"{RUN_DATE}-p{i}", game=g) for i, g in
           enumerate(["geography-quiz", "barrel-shooter", "rhyflitzer-zuerich", "hub"])]
    errors = check(new + OLD)
    assert any("4 new post" in e for e in errors), errors


def test_three_new_posts_pass():
    new = [post(id=f"{RUN_DATE}-p{i}", game=g) for i, g in
           enumerate(["geography-quiz", "barrel-shooter", "hub"])]
    assert check(new + OLD) == []


def test_two_new_posts_same_game_fail():
    new = [post(id=f"{RUN_DATE}-a"), post(id=f"{RUN_DATE}-b")]
    errors = check(new + OLD)
    assert any("geography-quiz" in e and "twice" in e for e in errors), errors


# --- date, id, game ---

def test_date_not_run_date_fails():
    errors = check([post(id="2026-12-27-geo-neue-karte", date="2026-12-27")] + OLD)
    assert any(RUN_DATE in e for e in errors), errors


def test_id_pattern_fails():
    errors = check([post(id=f"{RUN_DATE}-Neue Karte!")] + OLD)
    assert any("id" in e for e in errors), errors


def test_unknown_game_fails():
    errors = check([post(game="no-such-game")] + OLD)
    assert any("no-such-game" in e for e in errors), errors


# --- the play link ---

def test_play_host_not_allowed_fails():
    errors = check([post(play="https://example.com/game/")] + OLD)
    assert any("example.com" in e for e in errors), errors


def test_play_404_fails():
    errors = check([post()] + OLD, fetch=statuses(404))
    assert any("404" in e for e in errors), errors


def test_play_retries_then_passes():
    assert check([post()] + OLD, fetch=statuses(503, 503, 200)) == []


def test_play_fails_after_three_tries():
    errors = check([post()] + OLD, fetch=statuses(503, 503, 503, 200))
    assert any("503" in e for e in errors), errors


def test_play_is_optional():
    assert check([post(play=None)] + OLD, fetch=statuses(500)) == []


# --- wording ---

def test_commit_pattern_in_title_fails():
    errors = check([post(title={"de": "fix(map): Kamera ruhiger", "en": "A new map"})] + OLD)
    assert any("title.de" in e for e in errors), errors


def test_issue_ref_fails():
    errors = check([post(text={"de": "Neue Karte, siehe #123.", "en": "A new map."})] + OLD)
    assert any("text.de" in e for e in errors), errors


def test_backtick_fails():
    errors = check([post(text={"de": "Drücke `M`.", "en": "Press M."})] + OLD)
    assert any("text.de" in e for e in errors), errors


def test_filename_fails():
    errors = check([post(text={"de": "Neue Karte.", "en": "Rewrote game.js."})] + OLD)
    assert any("text.en" in e for e in errors), errors


def test_the_hub_domain_is_not_a_file_name():
    assert check([post(text={"de": "Jetzt auf freax.games.",
                             "en": "Now on freax.games."})] + OLD) == []


def test_sharp_s_in_german_fails():
    errors = check([post(text={"de": "Die Straße ist neu.", "en": "The road is new."})] + OLD)
    assert any("text.de" in e and "ss" in e for e in errors), errors


def test_title_71_chars_fails():
    errors = check([post(title={"de": "K" * 71, "en": "A new map"})] + OLD)
    assert any("title.de" in e and "70" in e for e in errors), errors


def test_title_70_chars_passes():
    assert check([post(title={"de": "K" * 70, "en": "A new map"})] + OLD) == []


def test_text_401_chars_fails():
    errors = check([post(text={"de": "K" * 401, "en": "A new map."})] + OLD)
    assert any("text.de" in e and "400" in e for e in errors), errors


def test_video_not_youtube_fails():
    errors = check([post(video="https://vimeo.com/12345")] + OLD)
    assert any("vimeo" in e for e in errors), errors


def test_schema_errors_from_build_news_are_reported():
    errors = check([post(title={"de": "Nur Deutsch"})] + OLD)
    assert any("title.en" in e for e in errors), errors


# --- CLI ---

def cli(tmp_path, old, new):
    """The CLI on files in tmp_path. The posts carry no play link, so nothing is fetched."""
    old_file = tmp_path / "old-posts.json"
    old_file.write_text(json.dumps(old))
    posts = tmp_path / "posts.json"
    posts.write_text(json.dumps(new))
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_news.py"),
         "--old", str(old_file), "--run-date", RUN_DATE, "--posts", str(posts)],
        capture_output=True, text=True)


def test_cli_passes_on_a_valid_file(tmp_path):
    done = cli(tmp_path, OLD, [post(play=None)] + OLD)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 new post" in done.stdout


def test_cli_fails_and_prints_the_errors(tmp_path):
    done = cli(tmp_path, OLD, [post(play=None, game="no-such-game")] + OLD)
    assert done.returncode == 1
    assert "no-such-game" in done.stdout + done.stderr


def test_token_in_text_fails():
    bad = post(text={"de": "Schau: sk-ant-oat01-abc", "en": "Look"})
    assert any("token" in e for e in check([bad] + OLD))


def test_token_in_play_url_fails():
    bad = post(play="https://geography-quiz.freax.games/?t=ghs_abcdefghijklmnop")
    assert any("token" in e for e in check([bad] + OLD))


def test_long_hex_run_fails():
    bad = post(text={"de": "Code 0123456789abcdef0123456789abcdef", "en": "x"})
    assert any("token" in e for e in check([bad] + OLD))
