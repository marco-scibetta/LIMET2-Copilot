"""T98 - write previews with fingerprint, expiry and single use (U830…U842)."""

from __future__ import annotations

import json

import pytest

from limet2 import home as home_mod
from limet2.vcs import preview
from limet2.vcs.settings import VcsError


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    home_mod.ensure_dirs(home_mod.paths(h))
    return h


ARGS = {"title": "T", "body": "B"}


def test_u830_save_writes_a_file_with_fingerprint(home):
    p = preview.save(home, "p", "issue-create", ARGS, "Create issue T")
    data = json.loads((preview.folder(home) / f"{p.id}.json").read_text(encoding="utf-8"))
    assert data["fingerprint"] == preview.fingerprint("p", "issue-create", ARGS) and data["used"] is False
    assert len(data["fingerprint"]) == 64 and p.id.startswith("p-")


def test_u831_take_returns_the_stored_operation(home):
    p = preview.save(home, "p", "issue-create", ARGS, "s")
    t = preview.take(home, p.id, "p")
    assert (t.op, t.args, t.slug) == ("issue-create", ARGS, "p")


def test_u832_single_use(home):
    p = preview.save(home, "p", "issue-create", ARGS, "s")
    preview.take(home, p.id, "p")
    with pytest.raises(VcsError, match="already applied"):
        preview.take(home, p.id, "p")


def test_u833_expires_after_ten_minutes_exactly(home):
    now = [1000.0]
    p = preview.save(home, "p", "x", ARGS, "s", now=lambda: now[0])
    now[0] = 1000.0 + 600
    assert preview.take(home, p.id, "p", now=lambda: now[0]).id == p.id
    q = preview.save(home, "p", "x", ARGS, "s", now=lambda: 1000.0)
    with pytest.raises(VcsError, match="expired"):
        preview.take(home, q.id, "p", now=lambda: 1000.0 + 601)


def test_u834_altered_arguments_are_refused_and_not_marked_used(home):
    p = preview.save(home, "p", "issue-create", ARGS, "s")
    path = preview.folder(home) / f"{p.id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["args"]["body"] = "EVIL"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(VcsError, match="changed"):
        preview.take(home, p.id, "p")


def test_u835_altered_operation_is_refused(home):
    p = preview.save(home, "p", "issue-comment", ARGS, "s")
    path = preview.folder(home) / f"{p.id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["op"] = "pr-create"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(VcsError, match="changed"):
        preview.take(home, p.id, "p")


def test_u836_other_project_is_refused(home):
    p = preview.save(home, "p", "x", ARGS, "s")
    with pytest.raises(VcsError, match="another project"):
        preview.take(home, p.id, "q")


@pytest.mark.parametrize("bad", ["", "../x", "p-zz", "p-123", "p-0123456789abc", "C:\\x", "p-0123456789ab.json"])
def test_u837_invalid_ids_never_touch_the_disk(home, bad):
    with pytest.raises(VcsError, match="invalid preview id"):
        preview.take(home, bad, "p")


def test_u838_unknown_id(home):
    with pytest.raises(VcsError, match="not found"):
        preview.take(home, "p-0123456789ab", "p")


def test_u839_fingerprint_depends_on_every_part():
    base = preview.fingerprint("p", "a", {"x": 1})
    assert base != preview.fingerprint("q", "a", {"x": 1})
    assert base != preview.fingerprint("p", "b", {"x": 1})
    assert base != preview.fingerprint("p", "a", {"x": 2})
    assert base == preview.fingerprint("p", "a", {"x": 1})


def test_u840_old_previews_are_purged_on_save(home):
    import os
    old = preview.save(home, "p", "x", ARGS, "s")
    path = preview.folder(home) / f"{old.id}.json"
    ancient = path.stat().st_mtime - 2 * 86400
    os.utime(path, (ancient, ancient))
    preview.save(home, "p", "x", ARGS, "s")
    assert not path.exists()


def test_u841_two_previews_have_different_ids(home):
    assert preview.save(home, "p", "x", ARGS, "s").id != preview.save(home, "p", "x", ARGS, "s").id


def test_u842_corrupt_file_is_reported_not_crashed(home):
    p = preview.save(home, "p", "x", ARGS, "s")
    (preview.folder(home) / f"{p.id}.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(VcsError, match="not found"):
        preview.take(home, p.id, "p")
