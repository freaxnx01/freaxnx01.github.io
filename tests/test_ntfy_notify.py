import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ntfy_notify as nn  # noqa: E402


def test_payload_of_a_success_is_default_priority():
    p = nn.payload("News", "3 Posts", "success", "https://run")
    assert p == {"topic": nn.TOPIC, "title": "News", "message": "3 Posts",
                 "priority": 3, "tags": ["newspaper"], "click": "https://run"}


def test_payload_of_a_failure_is_high_priority_and_says_so():
    p = nn.payload("News", "", "failure", "https://run")
    assert p["priority"] == 4
    assert p["tags"] == ["warning"]
    assert p["title"] == "News: fehlgeschlagen"
    assert p["message"] == "Lauf fehlgeschlagen, Details im Log."


def test_send_without_token_does_nothing(monkeypatch):
    calls = []
    monkeypatch.setattr(nn.urllib.request, "urlopen", lambda *a, **k: calls.append(a))
    assert nn.send({"topic": "t"}, token="") is False
    assert calls == []
