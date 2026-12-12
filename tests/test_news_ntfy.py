"""Tests for scripts/news_ntfy.py — announces new news posts on ntfy. No live sends."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import news_ntfy  # noqa: E402

GEO = {
    "id": "2026-12-12-geo-gleiche-orte",
    "date": "2026-12-12",
    "game": "geography-quiz",
    "title": {"de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?"},
    "text": {"de": "Neuer Modus mit **gleichnamigen** Orten.",
             "en": "New mode with places that **share a name**."},
    "images": ["news/img/2026-12-12-geo.webp"],
    "play": "https://geography-quiz.freax.games/?go=same-places",
}
SEPP = {
    "id": "2026-12-01-sepp-turnier",
    "date": "2026-12-01",
    "game": "tschau-sepp",
    "title": {"de": "Turnier", "en": "Tournament"},
    "text": {"de": "Mehrere Runden.", "en": "Several rounds."},
}
HUB = {
    "id": "2026-11-20-hub-news",
    "date": "2026-11-20",
    "game": "hub",
    "title": {"de": "News hier", "en": "News here"},
    "text": {"de": "Ab jetzt.", "en": "From now on."},
}


def test_new_ids_for_an_added_post():
    assert news_ntfy.new_ids([SEPP], [GEO, SEPP]) == [GEO["id"]]
    assert news_ntfy.new_ids([HUB], [GEO, SEPP, HUB]) == [GEO["id"], SEPP["id"]]


def test_no_new_ids_for_reword_reorder_delete():
    reworded = dict(GEO, title={"de": "Anders", "en": "Other"}, text={"de": "X", "en": "X"})
    assert news_ntfy.new_ids([GEO, SEPP], [reworded, SEPP]) == []
    assert news_ntfy.new_ids([GEO, SEPP], [SEPP, GEO]) == []
    assert news_ntfy.new_ids([GEO, SEPP], [SEPP]) == []
    assert news_ntfy.new_ids([GEO, SEPP], []) == []
    assert news_ntfy.new_ids([GEO], [GEO]) == []


@pytest.mark.parametrize("old", [None, []])
def test_no_previous_posts_is_a_silent_seed(old):
    assert news_ntfy.new_ids(old, [GEO, SEPP, HUB]) == []


def test_message_fields():
    assert news_ntfy.message(GEO) == {
        "topic": "freax-games",
        "title": "Buchs, Buchs oder Buchs?",
        "message": "Neuer Modus mit gleichnamigen Orten.",
        "click": "https://freax.games/news/#2026-12-12-geo-gleiche-orte",
        "attach": "https://freax.games/news/img/2026-12-12-geo.webp",
        "tags": ["video_game"],
    }


def test_message_without_images_has_no_attachment():
    payload = news_ntfy.message(SEPP)
    assert "attach" not in payload
    assert payload == {
        "topic": "freax-games",
        "title": "Turnier",
        "message": "Mehrere Runden.",
        "click": "https://freax.games/news/#2026-12-01-sepp-turnier",
        "tags": ["video_game"],
    }


def write(tmp_path, name, posts):
    path = tmp_path / name
    path.write_text(json.dumps(posts))
    return str(path)


def no_network(monkeypatch):
    def boom(*a, **kw):
        raise AssertionError("news_ntfy must not open the network here")

    monkeypatch.setattr(news_ntfy.urllib.request, "urlopen", boom)


def test_cli_dry_run_prints_the_payloads_and_sends_nothing(tmp_path, monkeypatch, capsys):
    no_network(monkeypatch)
    monkeypatch.setenv("NTFY_TOKEN", "t")
    code = news_ntfy.main(["--old", write(tmp_path, "old.json", [SEPP]),
                           "--new", write(tmp_path, "new.json", [GEO, SEPP]),
                           "--dry-run"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Buchs, Buchs oder Buchs?" in out
    assert "https://freax.games/news/#2026-12-12-geo-gleiche-orte" in out
    assert SEPP["title"]["de"] not in out, "only the new post is announced"


def test_cli_seed_sends_nothing_without_a_previous_file(tmp_path, monkeypatch, capsys):
    no_network(monkeypatch)
    code = news_ntfy.main(["--old", "-", "--new", write(tmp_path, "new.json", [GEO, SEPP])])
    assert code == 0
    assert "nothing to announce" in capsys.readouterr().out.lower()


def test_cli_seed_sends_nothing_for_an_empty_previous_file(tmp_path, monkeypatch, capsys):
    no_network(monkeypatch)
    code = news_ntfy.main(["--old", write(tmp_path, "old.json", []),
                           "--new", write(tmp_path, "new.json", [GEO])])
    assert code == 0
    assert "nothing to announce" in capsys.readouterr().out.lower()


def test_cli_posts_every_new_id_with_the_token(tmp_path, monkeypatch, capsys):
    sent = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(request, timeout=None):
        sent.append((request.full_url, dict(request.headers), json.loads(request.data)))
        return Response()

    monkeypatch.setattr(news_ntfy.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("NTFY_TOKEN", "secret-token")
    code = news_ntfy.main(["--old", write(tmp_path, "old.json", [HUB]),
                           "--new", write(tmp_path, "new.json", [GEO, SEPP, HUB])])
    assert code == 0
    assert [s[2]["title"] for s in sent] == ["Buchs, Buchs oder Buchs?", "Turnier"]
    url, headers, _ = sent[0]
    assert url == "https://ntfy.home.freaxnx01.ch/"
    assert headers["Authorization"] == "Bearer secret-token"
    assert headers["Content-type"] == "application/json"


def test_cli_fails_without_a_token(tmp_path, monkeypatch, capsys):
    no_network(monkeypatch)
    monkeypatch.delenv("NTFY_TOKEN", raising=False)
    code = news_ntfy.main(["--old", write(tmp_path, "old.json", [SEPP]),
                           "--new", write(tmp_path, "new.json", [GEO, SEPP])])
    assert code == 1
    assert "NTFY_TOKEN" in capsys.readouterr().err


def test_cli_fails_on_a_non_2xx_answer(tmp_path, monkeypatch, capsys):
    import urllib.error

    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(news_ntfy.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("NTFY_TOKEN", "t")
    code = news_ntfy.main(["--old", write(tmp_path, "old.json", [SEPP]),
                           "--new", write(tmp_path, "new.json", [GEO, SEPP])])
    assert code == 1
    assert "403" in capsys.readouterr().err
