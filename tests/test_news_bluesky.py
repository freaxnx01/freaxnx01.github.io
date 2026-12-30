"""Tests for scripts/news_bluesky.py — the Bluesky mirror of the news posts. No network."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import news_bluesky as nb  # noqa: E402

NOW = dt.datetime(2027, 1, 2, 10, 0, tzinfo=dt.timezone.utc)


def post(pid="2026-12-31-a", date="2026-12-31", title="Neu im Spiel",
         text="Ein **neuer** Modus.", images=None):
    result = {"id": pid, "date": date, "title": {"de": title, "en": "T"},
              "text": {"de": text, "en": "t"}}
    if images:
        result["images"] = images
    return result


def feed_with(uri, as_facet=False):
    record = {"facets": [{"features": [{"uri": uri}]}]} if as_facet \
        else {"embed": {"external": {"uri": uri}}}
    return {"feed": [{"post": {"record": record}}]}


def test_due_posts_skips_posts_before_start():
    old, new = post("old", "2026-12-30"), post("new", "2026-12-31")
    assert [p["id"] for p in nb.due_posts([new, old], set())] == ["new"]


def test_due_posts_orders_oldest_first():
    a, b, c = post("a", "2027-01-03"), post("b", "2027-01-01"), post("c", "2027-01-01")
    assert [p["id"] for p in nb.due_posts([a, b, c], set())] == ["c", "b", "a"]


def test_due_posts_ignores_broken_entries():
    assert nb.due_posts([None, {"id": "x", "date": "nope"}, {"date": "2027-01-01"}], set()) == []


def test_due_posts_skips_posts_already_in_feed():
    a, b = post("a"), post("b")
    seen = nb.seen_urls(feed_with(nb.news_url(a)))
    assert [p["id"] for p in nb.due_posts([a, b], seen)] == ["b"]


def test_seen_urls_reads_cards_and_facets():
    assert nb.seen_urls(feed_with("https://x/1")) == {"https://x/1"}
    assert nb.seen_urls(feed_with("https://x/2", as_facet=True)) == {"https://x/2"}
    assert nb.seen_urls({}) == set()


def test_news_url_uses_post_id_anchor():
    assert nb.news_url(post("2026-12-31-a")) == "https://freax.games/news/#2026-12-31-a"


def test_post_text_has_title_teaser_and_tags_without_bold_markers():
    text = nb.post_text(post())
    assert text == "Neu im Spiel\n\nEin neuer Modus.\n\n#indiedev #browsergame"


def test_post_text_never_exceeds_limit_with_umlauts_and_emoji():
    long = "Schöne Überraschung 🚂 " * 60
    text = nb.post_text(post(title="Ä" * 400, text=long))
    assert nb.graphemes(text) <= nb.MAX_GRAPHEMES
    text = nb.post_text(post(text=long))
    assert nb.graphemes(text) <= nb.MAX_GRAPHEMES
    assert "…" in text and text.endswith("#indiedev #browsergame")


def test_truncate_keeps_short_text_and_marks_cut():
    assert nb.truncate("kurz", 10) == "kurz"
    cut = nb.truncate("abcdefghijklmnop", 8)
    assert len(cut) == 8 and cut.endswith("…")
    assert nb.truncate("x", 0) == ""


def test_hashtag_facets_use_utf8_byte_offsets():
    text = nb.post_text(post(title="Grüsse 🚂 aus Zürich"))
    raw = text.encode()
    facets = nb.hashtag_facets(text)
    assert [f["features"][0]["tag"] for f in facets] == ["indiedev", "browsergame"]
    for facet in facets:
        index = facet["index"]
        assert raw[index["byteStart"]:index["byteEnd"]].decode() == "#" + facet["features"][0]["tag"]
    assert facets[0]["index"]["byteStart"] > text.index("#indiedev")  # bytes, not characters


def test_record_shape():
    rec = nb.record(post(), {"$type": "blob"}, NOW)
    assert rec["$type"] == "app.bsky.feed.post"
    assert rec["langs"] == ["de"]
    assert rec["createdAt"] == "2027-01-02T10:00:00.000Z"
    external = rec["embed"]["external"]
    assert rec["embed"]["$type"] == "app.bsky.embed.external"
    assert external["uri"] == "https://freax.games/news/#2026-12-31-a"
    assert external["title"] == "Neu im Spiel"
    assert external["description"] == "Ein neuer Modus."
    assert external["thumb"] == {"$type": "blob"}
    assert len(rec["facets"]) == 2


def test_record_without_thumb_has_no_thumb_key():
    assert "thumb" not in nb.record(post(), None, NOW)["embed"]["external"]


def test_thumb_path_needs_existing_small_file(tmp_path):
    (tmp_path / "small.webp").write_bytes(b"x" * 10)
    (tmp_path / "big.webp").write_bytes(b"x" * (nb.MAX_THUMB_BYTES + 1))
    assert nb.thumb_path(post(images=["small.webp"]), tmp_path) == tmp_path / "small.webp"
    assert nb.thumb_path(post(images=["big.webp"]), tmp_path) is None
    assert nb.thumb_path(post(images=["missing.webp"]), tmp_path) is None
    assert nb.thumb_path(post(), tmp_path) is None


def test_pds_of_reads_didDoc_service():
    session = {"didDoc": {"service": [
        {"id": "#atproto_pds", "serviceEndpoint": "https://pds.example/"}]}}
    assert nb.pds_of(session) == "https://pds.example"
    with pytest.raises(ValueError):
        nb.pds_of({"didDoc": {}})
