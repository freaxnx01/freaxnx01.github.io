"""Tests for scripts/news_state.py — what the news autopilot remembers between runs."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import news_state  # noqa: E402

RUN_DATE = "2026-12-28"
CANDIDATES = {
    "rhyflitzer": {
        "since": "2026-12-14",
        "beta": False,
        "entries": [
            {"section": "Added", "text": "Super Cub am Flugplatz", "date": None,
             "hash": "aaaaaaaaaaaa"},
            {"section": "Fixed", "text": "Kamera im Tunnel", "date": "2026-12-20",
             "hash": "bbbbbbbbbbbb"},
        ],
    },
    "halberdia": {
        "since": "2026-12-14",
        "beta": True,
        "entries": [{"section": "Added", "text": "Wikinger", "date": None,
                     "hash": "cccccccccccc"}],
    },
}


def test_record_sets_last_run():
    state = news_state.record({"last_run": "2026-12-21", "seen": {}}, {}, RUN_DATE)
    assert state["last_run"] == RUN_DATE


def test_record_adds_all_hashes_picked_or_not():
    state = news_state.record({"last_run": None, "seen": {}}, CANDIDATES, RUN_DATE)
    assert state["seen"] == {"aaaaaaaaaaaa": RUN_DATE, "bbbbbbbbbbbb": RUN_DATE,
                             "cccccccccccc": RUN_DATE}


def test_record_keeps_the_first_date_of_a_known_hash():
    before = {"last_run": "2026-12-21", "seen": {"aaaaaaaaaaaa": "2026-12-21"}}
    state = news_state.record(before, CANDIDATES, RUN_DATE)
    assert state["seen"]["aaaaaaaaaaaa"] == "2026-12-21"
    assert state["seen"]["bbbbbbbbbbbb"] == RUN_DATE


def test_record_prunes_older_than_180_days():
    before = {"last_run": "2026-12-21", "seen": {
        "old000000000": "2026-06-30",   # 181 days before the run date
        "edge00000000": "2026-07-01",   # exactly 180 days
        "fresh0000000": "2026-12-01",
    }}
    state = news_state.record(before, {}, RUN_DATE)
    assert "old000000000" not in state["seen"]
    assert state["seen"]["edge00000000"] == "2026-07-01"
    assert state["seen"]["fresh0000000"] == "2026-12-01"


def test_record_drops_unreadable_dates():
    state = news_state.record({"last_run": None, "seen": {"junk00000000": "someday"}},
                              {}, RUN_DATE)
    assert "junk00000000" not in state["seen"]


def test_record_does_not_touch_the_state_it_was_given():
    before = {"last_run": "2026-12-21", "seen": {}}
    news_state.record(before, CANDIDATES, RUN_DATE)
    assert before == {"last_run": "2026-12-21", "seen": {}}


def test_cli_writes_the_state_file(tmp_path, capsys):
    candidates = tmp_path / "candidates.json"
    candidates.write_text(json.dumps(CANDIDATES))
    state = tmp_path / "auto-state.json"
    assert news_state.main(["--candidates", str(candidates), "--run-date", RUN_DATE,
                            "--state", str(state)]) == 0
    written = json.loads(state.read_text())
    assert written["last_run"] == RUN_DATE
    assert len(written["seen"]) == 3
    assert RUN_DATE in capsys.readouterr().out


def test_cli_without_candidates_still_advances_the_run_date(tmp_path):
    state = tmp_path / "auto-state.json"
    state.write_text(json.dumps({"last_run": "2026-12-21", "seen": {}}))
    assert news_state.main(["--run-date", RUN_DATE, "--state", str(state)]) == 0
    assert json.loads(state.read_text()) == {"last_run": RUN_DATE, "seen": {}}


def test_the_committed_state_file_is_readable():
    state = json.loads((ROOT / "news" / "auto-state.json").read_text())
    assert set(state) == {"last_run", "seen"}
    assert isinstance(state["seen"], dict)
