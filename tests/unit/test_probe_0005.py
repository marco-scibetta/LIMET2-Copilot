"""Probe fixtures of change 0005 (dashboard): they pin the facts later tasks rely on."""

import json
from datetime import datetime
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "probe_0005"


def _load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_sessions_fixture_matches_declared_contract():
    outcomes = _load("outcomes.json")["sessions_list"]
    data = _load("copilot_sessions_list.json")
    assert list(data) == [outcomes["root_key"]]
    assert data["sessions"]
    for session in data["sessions"]:
        assert set(session) == set(outcomes["required_keys"])
        for key, value in session.items():
            if key not in outcomes["nullable_keys"]:
                assert value is not None, key
        for key in ("createdAt", "modifiedAt"):
            datetime.fromisoformat(session[key].replace("Z", "+00:00"))


def test_sessions_fixture_covers_null_and_non_ascii_values():
    sessions = _load("copilot_sessions_list.json")["sessions"]
    assert any(s["repository"] is None and s["branch"] is None for s in sessions)
    assert any(not s["cwd"].isascii() for s in sessions)


def test_outcomes_table_is_complete_and_coherent():
    outcomes = _load("outcomes.json")
    assert outcomes["vite_build"]["deterministic_same_machine"] is True
    assert outcomes["vite_build"]["cross_os_verified"] is False
    assert {"DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP"} <= set(
        outcomes["detached_start_windows"]["creationflags"]
    )
    assert outcomes["detached_start_windows"]["survives_parent_exit"] is True
    assert outcomes["sessions_list"]["command"][:4] == ["copilot", "sessions", "list", "--json"]
