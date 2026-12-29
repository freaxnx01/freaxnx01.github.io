#!/usr/bin/env python3
"""Monday report on the last newsletter: Brevo's numbers as one German line for ntfy.

    python3 scripts/news_stats.py      # print the report of the latest sent campaign

Only a campaign sent in the last three days is reported; otherwise the script prints
"no campaign this week". Reads BREVO_STATS_API_KEY (falling back to BREVO_API_KEY) and
BREVO_LIST_ID from the environment. A key without contacts permission still reports the
campaign, only the subscriber count is then unknown.
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.brevo.com/v3"
TIMEOUT = 30
RECENT_DAYS = 3
FIELDS = ("delivered", "uniqueViews", "clickers", "unsubscriptions",
          "hardBounces", "softBounces", "complaints")


def _get(path: str, api_key: str) -> dict:
    request = urllib.request.Request(
        f"{API}{path}", headers={"Accept": "application/json", "api-key": api_key})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return json.loads(answer.read() or b"{}")


def _parse_time(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_recent(campaign: dict, now: str) -> bool:
    """True when the campaign went out within RECENT_DAYS before `now`."""
    sent = campaign.get("sentDate")
    if not sent:
        return False
    return _parse_time(now) - _parse_time(sent) <= dt.timedelta(days=RECENT_DAYS)


def totals(statistics: dict) -> dict:
    """The campaign's counts summed over its lists; globalStats when there are none."""
    rows = statistics.get("campaignStats") or [statistics.get("globalStats") or {}]
    return {field: sum(int(row.get(field) or 0) for row in rows) for field in FIELDS}


def message(campaign: dict, counts: dict, subscribers: int | None) -> str:
    bounces = counts["hardBounces"] + counts["softBounces"]
    audience = (str(subscribers) if subscribers is not None
                else "? (API-Key ohne Kontakte-Leserecht)")
    return (f"{campaign.get('name', 'Newsletter')}: {counts['delivered']} zugestellt, "
            f"{counts['uniqueViews']} geöffnet (ungenau), {counts['clickers']} geklickt, "
            f"{counts['unsubscriptions']} abgemeldet, {bounces} Bounces, "
            f"{counts['complaints']} Spam. Abonnenten: {audience}")


def subscriber_count(api_key: str, list_id: int) -> int | None:
    """The list's subscribers, or None when the key may not read contacts."""
    try:
        answer = _get(f"/contacts/lists/{list_id}", api_key)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            return None
        raise
    return int(answer.get("uniqueSubscribers") or answer.get("totalSubscribers") or 0)


def report(api_key: str, list_id: int, now: str) -> str:
    """The report line for the latest sent campaign, or "" when none is recent."""
    found = _get("/emailCampaigns?type=classic&status=sent&limit=1&offset=0&sort=desc",
                 api_key).get("campaigns") or []
    if not found or not is_recent(found[0], now):
        return ""
    campaign = _get(f"/emailCampaigns/{found[0]['id']}", api_key)
    counts = totals(campaign.get("statistics") or {})
    return message(campaign, counts, subscriber_count(api_key, list_id))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--now", default=dt.datetime.now(dt.timezone.utc).isoformat())
    args = parser.parse_args(argv)

    api_key = os.environ.get("BREVO_STATS_API_KEY") or os.environ.get("BREVO_API_KEY", "")
    list_id = os.environ.get("BREVO_LIST_ID", "")
    if not api_key:
        print("BREVO_API_KEY is not set", file=sys.stderr)
        return 1
    if not list_id.isdigit():
        print(f"BREVO_LIST_ID must be a number, got {list_id!r}", file=sys.stderr)
        return 1
    try:
        line = report(api_key, int(list_id), args.now)
    except (urllib.error.URLError, OSError, ValueError) as error:
        print(f"Brevo refused the statistics: {error}", file=sys.stderr)
        return 1
    print(line or "no campaign this week")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
