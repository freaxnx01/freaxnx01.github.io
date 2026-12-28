"""Send one push about a workflow run to the homelab ntfy.

Usage: ntfy_notify.py --title T --message M --status success|failure|cancelled --click URL
Reads the token from NTFY_TOKEN; without it the script does nothing (dormant).
JSON publishing keeps umlauts intact, which HTTP headers would not.
"""
import argparse
import json
import os
import sys
import urllib.request

SERVER = "https://ntfy.home.freaxnx01.ch"
TOPIC = "freax-games-news"


def payload(title: str, message: str, status: str, click: str) -> dict:
    """The ntfy JSON message for one run: failures loud, everything else normal."""
    if status != "success":
        return {"topic": TOPIC, "title": f"{title}: fehlgeschlagen",
                "message": message or "Lauf fehlgeschlagen, Details im Log.",
                "priority": 4, "tags": ["warning"], "click": click}
    return {"topic": TOPIC, "title": title, "message": message,
            "priority": 3, "tags": ["newspaper"], "click": click}


def send(body: dict, token: str) -> bool:
    """Publish the message; False (and nothing sent) when no token is configured."""
    if not token:
        print("NTFY_TOKEN not set; no push sent")
        return False
    request = urllib.request.Request(
        SERVER, data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        print(f"ntfy: {response.status}")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", required=True)
    parser.add_argument("--message", default="")
    parser.add_argument("--status", default="success")
    parser.add_argument("--click", default="")
    args = parser.parse_args(argv)
    try:
        send(payload(args.title, args.message, args.status, args.click),
             os.environ.get("NTFY_TOKEN", ""))
    except OSError as error:
        # A push must never fail the run it reports on.
        print(f"::warning::ntfy push failed: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
