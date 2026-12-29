"""Tests for scripts/news_digest.py — the weekly newsletter digest. No live sends."""
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import news_digest  # noqa: E402

TODAY = "2026-12-12"

GEO = {
    "id": "2026-12-12-geo-gleiche-orte",
    "date": "2026-12-12",
    "game": "geography-quiz",
    "title": {"de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?"},
    "text": {"de": "Neuer Modus mit **gleichnamigen** Orten.",
             "en": "New mode with places that **share a name**."},
    "images": ["news/img/2026-12-12-geo.webp", "news/img/2026-12-12-geo-2.webp"],
    "play": "https://geography-quiz.freax.games/?go=same-places",
}
SEPP = {
    "id": "2026-12-10-sepp-turnier",
    "date": "2026-12-10",
    "game": "tschau-sepp",
    "title": {"de": "Turnier", "en": "Tournament"},
    "text": {"de": "Mehrere Runden.", "en": "Several rounds."},
}
HUB = {
    "id": "2026-12-06-hub-news",
    "date": "2026-12-06",
    "game": "hub",
    "title": {"de": "News hier", "en": "News here"},
    "text": {"de": "Ab jetzt.", "en": "From now on."},
}
OLD = {
    "id": "2026-12-05-zu-alt",
    "date": "2026-12-05",
    "game": "tschau-sepp",
    "title": {"de": "Letzte Woche", "en": "Last week"},
    "text": {"de": "Alt.", "en": "Old."},
}
FUTURE = {
    "id": "2026-12-13-noch-nicht",
    "date": "2026-12-13",
    "game": "tschau-sepp",
    "title": {"de": "Morgen", "en": "Tomorrow"},
    "text": {"de": "Noch nicht.", "en": "Not yet."},
}


# --- week_posts ---

def test_week_posts_takes_the_seven_days_up_to_today():
    posts = [FUTURE, GEO, SEPP, HUB, OLD]
    assert [p["id"] for p in news_digest.week_posts(posts, TODAY)] == \
        [GEO["id"], SEPP["id"], HUB["id"]]


def test_week_posts_boundaries():
    """today-6 is in, today-7 is out, a future date is out."""
    assert news_digest.week_posts([HUB], TODAY) == [HUB]       # today-6
    assert news_digest.week_posts([OLD], TODAY) == []          # today-7
    assert news_digest.week_posts([FUTURE], TODAY) == []       # tomorrow
    assert news_digest.week_posts([GEO], TODAY) == [GEO]       # today


def test_week_posts_sorts_newest_first_and_ignores_junk():
    posts = [SEPP, GEO, {"id": "broken"}, "nope"]
    assert [p["id"] for p in news_digest.week_posts(posts, TODAY)] == [GEO["id"], SEPP["id"]]


# --- digest_html ---

def test_digest_html_escapes_markup_and_keeps_bold():
    post = dict(SEPP, text={"de": "<script>alert(1)</script> und **fett**", "en": "x"})
    html = news_digest.digest_html([post])
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<strong>fett</strong>" in html


def test_digest_html_is_german():
    html = news_digest.digest_html([GEO])
    assert "Buchs, Buchs oder Buchs?" in html
    assert "Buchs, Buchs or Buchs?" not in html
    assert "Jetzt spielen" in html
    assert "Mehr lesen" in html
    assert "12.12.2026" in html, "German date format, like the news page"


def test_digest_beta_post_shows_beta():
    beta = dict(GEO, beta=True)
    assert "Buchs, Buchs oder Buchs? (Beta)" in news_digest.digest_html([beta])
    assert "(Beta)" not in news_digest.digest_html([GEO])


def test_digest_html_uses_the_first_image_absolute():
    html = news_digest.digest_html([GEO])
    assert 'src="https://freax.games/news/img/2026-12-12-geo.webp"' in html
    assert 'width="560"' in html
    assert "2026-12-12-geo-2.webp" not in html, "only the first image belongs in the mail"


VIDEO_POST = {
    "id": "2026-12-11-jets",
    "date": "2026-12-11",
    "game": "rhyflitzer",
    "title": {"de": "Neue Jets", "en": "New jets"},
    "text": {"de": "Flieg.", "en": "Fly."},
    "video": "https://www.youtube.com/watch?v=tGSdWUjFgFU",
}


def test_digest_html_shows_the_video_thumbnail_when_a_post_has_no_image():
    html = news_digest.digest_html([VIDEO_POST], cards={})
    thumb = 'src="https://i.ytimg.com/vi/tGSdWUjFgFU/maxresdefault.jpg"'
    assert thumb in html
    # the thumbnail itself opens the video
    link = html.index('href="https://www.youtube.com/watch?v=tGSdWUjFgFU"')
    assert link < html.index(thumb)


def test_digest_html_links_the_video():
    html = news_digest.digest_html([VIDEO_POST], cards={})
    assert "Video ansehen" in html


def test_digest_html_prefers_the_post_image_over_the_video_thumbnail():
    post = dict(VIDEO_POST, images=["news/img/2026-12-11-jets.webp"])
    html = news_digest.digest_html([post], cards={})
    assert "https://freax.games/news/img/2026-12-11-jets.webp" in html
    assert "i.ytimg.com" not in html
    assert "Video ansehen" in html


def test_digest_html_without_video_has_no_video_link():
    assert "Video ansehen" not in news_digest.digest_html([SEPP], cards={})


def test_digest_html_links_the_post_anchor():
    html = news_digest.digest_html([GEO, SEPP])
    assert f'href="https://freax.games/news/#{GEO["id"]}"' in html
    assert f'href="https://freax.games/news/#{SEPP["id"]}"' in html


def test_digest_html_footer_has_unsubscribe_and_privacy():
    html = news_digest.digest_html([GEO])
    assert "{{ unsubscribe }}" in html
    assert "https://freax.games/privacy/" in html


def test_digest_html_has_no_iframe_and_no_script():
    html = news_digest.digest_html([GEO, SEPP, HUB])
    assert "<iframe" not in html
    assert "<script" not in html


def test_digest_html_play_link_from_post_card_or_hub():
    html = news_digest.digest_html([GEO, SEPP, HUB])
    assert 'href="https://geography-quiz.freax.games/?go=same-places"' in html, "post play"
    assert 'href="https://tschau-sepp.freax.games/"' in html, "the card's play link"
    assert 'href="https://freax.games/"' in html, "hub posts fall back to the hub"


def test_digest_html_of_an_unknown_game_falls_back_to_the_hub():
    post = dict(SEPP, game="does-not-exist")
    assert 'href="https://freax.games/"' in news_digest.digest_html([post])


# --- UTM tags ---

def test_with_utm_tags_a_game_link():
    assert news_digest.with_utm("https://tschau-sepp.freax.games/", "news-2026-12-12") == (
        "https://tschau-sepp.freax.games/"
        "?utm_source=newsletter&utm_medium=email&utm_campaign=news-2026-12-12")


def test_with_utm_keeps_query_and_anchor():
    assert news_digest.with_utm(
        "https://geography-quiz.freax.games/?go=same-places", "c") == (
        "https://geography-quiz.freax.games/?go=same-places"
        "&utm_source=newsletter&utm_medium=email&utm_campaign=c")
    assert news_digest.with_utm("https://freax.games/news/#post-1", "c") == (
        "https://freax.games/news/"
        "?utm_source=newsletter&utm_medium=email&utm_campaign=c#post-1")


def test_with_utm_leaves_youtube_alone():
    url = "https://www.youtube.com/watch?v=tGSdWUjFgFU"
    assert news_digest.with_utm(url, "c") == url


def test_digest_html_with_campaign_tags_play_more_and_hub_links():
    html = news_digest.digest_html([GEO, VIDEO_POST], cards={}, campaign="news-x")
    tag = "utm_source=newsletter&amp;utm_medium=email&amp;utm_campaign=news-x"
    assert f'href="https://geography-quiz.freax.games/?go=same-places&amp;{tag}"' in html
    assert f'href="https://freax.games/news/?{tag}#{GEO["id"]}"' in html
    assert f'href="https://freax.games/?{tag}"' in html, "footer hub link"
    assert 'href="https://www.youtube.com/watch?v=tGSdWUjFgFU"' in html
    assert "{{ unsubscribe }}" in html


def test_digest_html_without_campaign_has_no_utm():
    assert "utm_" not in news_digest.digest_html([GEO, SEPP, HUB])


# --- subject ---

def test_subject_singular_names_the_post():
    assert news_digest.subject([GEO]) == "Neu auf freax.games: Buchs, Buchs oder Buchs?"


def test_subject_plural_counts_the_posts():
    assert news_digest.subject([GEO, SEPP]) == "Neu auf freax.games: 2 Neuigkeiten"
    assert news_digest.subject([GEO, SEPP, HUB]) == "Neu auf freax.games: 3 Neuigkeiten"


# --- campaign_payload ---

def test_campaign_payload_keys_and_values():
    payload = news_digest.campaign_payload([GEO], 7, TODAY)
    assert set(payload) == {"name", "sender", "subject", "htmlContent", "recipients"}
    assert payload["name"] == f"News {TODAY}"
    assert payload["sender"] == {"name": "freax.games", "email": "news@freax.games"}
    assert payload["subject"] == news_digest.subject([GEO])
    assert payload["htmlContent"] == news_digest.digest_html([GEO], campaign=f"news-{TODAY}")
    assert payload["recipients"] == {"listIds": [7]}


# --- send ---

class FakeResponse:
    def __init__(self, status=200, body=b""):
        self.status = status
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(responses, calls):
    """A urlopen replacement that records (url, headers, body) and replays responses."""
    def opener(request, timeout=None):
        calls.append({
            "url": request.full_url,
            "method": request.get_method(),
            "api_key": request.get_header("Api-key"),
            "body": request.data,
        })
        answer = responses[len(calls) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer
    return opener


def test_send_creates_the_campaign_and_sends_it(monkeypatch):
    calls = []
    monkeypatch.setattr(news_digest.urllib.request, "urlopen", fake_opener(
        [FakeResponse(201, b'{"id": 42}'), FakeResponse(204)], calls))

    assert news_digest.send({"name": "News"}, "key-123") == 42
    assert [c["url"] for c in calls] == [
        "https://api.brevo.com/v3/emailCampaigns",
        "https://api.brevo.com/v3/emailCampaigns/42/sendNow",
    ]
    assert [c["method"] for c in calls] == ["POST", "POST"]
    assert {c["api_key"] for c in calls} == {"key-123"}
    assert json.loads(calls[0]["body"]) == {"name": "News"}


def test_send_raises_on_unauthorized(monkeypatch):
    error = urllib.error.HTTPError(news_digest.API, 401, "Unauthorized", {}, None)
    monkeypatch.setattr(news_digest.urllib.request, "urlopen", fake_opener([error], []))
    with pytest.raises(urllib.error.HTTPError):
        news_digest.send({"name": "News"}, "wrong-key")


def test_send_raises_on_an_unexpected_status(monkeypatch):
    monkeypatch.setattr(news_digest.urllib.request, "urlopen",
                        fake_opener([FakeResponse(401, b"nope")], []))
    with pytest.raises(urllib.error.HTTPError):
        news_digest.send({"name": "News"}, "wrong-key")


# --- CLI ---

@pytest.fixture
def no_network(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the digest must not open the network here")
    monkeypatch.setattr(news_digest.urllib.request, "urlopen", boom)


def posts_file(tmp_path, posts):
    path = tmp_path / "posts.json"
    path.write_text(json.dumps(posts))
    return str(path)


def test_cli_without_posts_of_the_week_sends_nothing(tmp_path, capsys, monkeypatch,
                                                     no_network):
    monkeypatch.setenv("BREVO_API_KEY", "key-123")
    monkeypatch.setenv("BREVO_LIST_ID", "7")
    code = news_digest.main(["--today", TODAY, "--posts", posts_file(tmp_path, [OLD])])
    assert code == 0
    assert "no posts this week" in capsys.readouterr().out


def test_cli_dry_run_prints_the_mail_and_sends_nothing(tmp_path, capsys, monkeypatch,
                                                       no_network):
    monkeypatch.setenv("BREVO_API_KEY", "key-123")
    monkeypatch.setenv("BREVO_LIST_ID", "7")
    code = news_digest.main(
        ["--today", TODAY, "--dry-run", "--posts", posts_file(tmp_path, [GEO, SEPP, OLD])])
    out = capsys.readouterr().out
    assert code == 0
    assert news_digest.subject([GEO, SEPP]) in out
    assert "{{ unsubscribe }}" in out
    assert OLD["title"]["de"] not in out


def test_cli_dry_run_works_without_credentials(tmp_path, monkeypatch, no_network):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.delenv("BREVO_LIST_ID", raising=False)
    assert news_digest.main(
        ["--today", TODAY, "--dry-run", "--posts", posts_file(tmp_path, [GEO])]) == 0


def test_cli_without_credentials_fails(tmp_path, capsys, monkeypatch, no_network):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("BREVO_LIST_ID", "7")
    assert news_digest.main(
        ["--today", TODAY, "--posts", posts_file(tmp_path, [GEO])]) == 1
    assert "BREVO_API_KEY" in capsys.readouterr().err


def test_cli_sends_the_campaign(tmp_path, capsys, monkeypatch):
    sent = []
    monkeypatch.setattr(news_digest, "send",
                        lambda payload, api_key: sent.append((payload, api_key)) or 42)
    monkeypatch.setenv("BREVO_API_KEY", "key-123")
    monkeypatch.setenv("BREVO_LIST_ID", "7")
    code = news_digest.main(["--today", TODAY, "--posts", posts_file(tmp_path, [GEO, OLD])])
    assert code == 0
    assert sent == [(news_digest.campaign_payload([GEO], 7, TODAY), "key-123")]
    assert "42" in capsys.readouterr().out


def test_cli_reports_a_refused_send(tmp_path, capsys, monkeypatch):
    def boom(payload, api_key):
        raise urllib.error.HTTPError(news_digest.API, 500, "boom", {}, None)
    monkeypatch.setattr(news_digest, "send", boom)
    monkeypatch.setenv("BREVO_API_KEY", "key-123")
    monkeypatch.setenv("BREVO_LIST_ID", "7")
    assert news_digest.main(["--today", TODAY, "--posts", posts_file(tmp_path, [GEO])]) == 1
    assert "Brevo" in capsys.readouterr().err
