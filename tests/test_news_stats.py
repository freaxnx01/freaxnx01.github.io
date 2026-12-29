"""Tests for scripts/news_stats.py — the Monday newsletter report. No live API calls."""
import io
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import news_stats  # noqa: E402

NOW = "2027-01-04T07:00:00Z"
CAMPAIGN = {"id": 9, "name": "News 2027-01-03", "sentDate": "2027-01-03T17:00:12.000Z"}
STATS = {"campaignStats": [
    {"listId": 3, "delivered": 14, "uniqueViews": 6, "clickers": 3, "unsubscriptions": 1,
     "hardBounces": 1, "softBounces": 0, "complaints": 0},
]}


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_api(routes, calls):
    """urlopen replacement: answers by URL prefix, records the URLs it saw."""
    def opener(request, timeout=None):
        url = request.full_url
        calls.append(url)
        for prefix, answer in routes.items():
            if url.startswith(prefix):
                if isinstance(answer, Exception):
                    raise answer
                return FakeResponse(json.dumps(answer).encode())
        raise AssertionError(f"unexpected call {url}")
    return opener


def forbidden(url):
    return urllib.error.HTTPError(url, 403, "Forbidden", {}, None)


def test_totals_sums_the_campaign_stats_of_all_lists():
    stats = {"campaignStats": [dict(STATS["campaignStats"][0]),
                               dict(STATS["campaignStats"][0], delivered=1)]}
    assert news_stats.totals(stats)["delivered"] == 15


def test_totals_falls_back_to_global_stats():
    assert news_stats.totals({"globalStats": {"delivered": 4}})["delivered"] == 4
    assert news_stats.totals({})["clickers"] == 0


def test_is_recent_only_within_three_days():
    assert news_stats.is_recent(CAMPAIGN, NOW)
    assert not news_stats.is_recent(dict(CAMPAIGN, sentDate="2026-12-27T17:00:00Z"), NOW)
    assert not news_stats.is_recent({"id": 1}, NOW)


def test_message_names_every_number_and_the_subscribers():
    text = news_stats.message(CAMPAIGN, news_stats.totals(STATS), 15)
    assert text == ("News 2027-01-03: 14 zugestellt, 6 geöffnet (ungenau), 3 geklickt, "
                    "1 abgemeldet, 1 Bounces, 0 Spam. Abonnenten: 15")


def test_message_without_contacts_permission():
    text = news_stats.message(CAMPAIGN, news_stats.totals(STATS), None)
    assert text.endswith("Abonnenten: ? (API-Key ohne Kontakte-Leserecht)")


def test_report_reads_the_latest_sent_campaign_and_the_list(monkeypatch):
    calls = []
    monkeypatch.setattr(news_stats.urllib.request, "urlopen", fake_api({
        "https://api.brevo.com/v3/emailCampaigns?": {"campaigns": [CAMPAIGN]},
        "https://api.brevo.com/v3/emailCampaigns/9": dict(CAMPAIGN, statistics=STATS),
        "https://api.brevo.com/v3/contacts/lists/3": {"uniqueSubscribers": 15},
    }, calls))
    assert news_stats.report("key", 3, NOW).endswith("Abonnenten: 15")
    assert "status=sent" in calls[0] and "sort=desc" in calls[0] and "limit=1" in calls[0]


def test_report_survives_a_key_without_contacts(monkeypatch):
    url = "https://api.brevo.com/v3/contacts/lists/3"
    monkeypatch.setattr(news_stats.urllib.request, "urlopen", fake_api({
        "https://api.brevo.com/v3/emailCampaigns?": {"campaigns": [CAMPAIGN]},
        "https://api.brevo.com/v3/emailCampaigns/9": dict(CAMPAIGN, statistics=STATS),
        url: forbidden(url),
    }, []))
    assert "Kontakte-Leserecht" in news_stats.report("key", 3, NOW)


def test_report_is_empty_without_a_recent_campaign(monkeypatch):
    old = dict(CAMPAIGN, sentDate="2026-12-20T17:00:00Z")
    monkeypatch.setattr(news_stats.urllib.request, "urlopen", fake_api({
        "https://api.brevo.com/v3/emailCampaigns?": {"campaigns": [old]},
    }, []))
    assert news_stats.report("key", 3, NOW) == ""
    monkeypatch.setattr(news_stats.urllib.request, "urlopen", fake_api({
        "https://api.brevo.com/v3/emailCampaigns?": {"campaigns": []},
    }, []))
    assert news_stats.report("key", 3, NOW) == ""


def test_cli_without_credentials_fails(capsys, monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.delenv("BREVO_STATS_API_KEY", raising=False)
    monkeypatch.setenv("BREVO_LIST_ID", "3")
    assert news_stats.main([]) == 1
    assert "BREVO_API_KEY" in capsys.readouterr().err


def test_cli_prints_the_report(capsys, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "key")
    monkeypatch.setenv("BREVO_LIST_ID", "3")
    monkeypatch.setattr(news_stats, "report", lambda key, list_id, now: "News x: ok")
    assert news_stats.main([]) == 0
    assert capsys.readouterr().out.strip() == "News x: ok"


def test_cli_without_a_campaign_says_so(capsys, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "key")
    monkeypatch.setenv("BREVO_LIST_ID", "3")
    monkeypatch.setattr(news_stats, "report", lambda key, list_id, now: "")
    assert news_stats.main([]) == 0
    assert capsys.readouterr().out.strip() == "no campaign this week"
