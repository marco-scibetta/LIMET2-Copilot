"""Atomic write: transient lock on the rename (Windows scanners) is retried."""

from __future__ import annotations

import os

import pytest

from limet2 import fsutil


def test_scrittura_atomica_riprova_il_rename_bloccato_per_poco(tmp_path, monkeypatch):
    target = tmp_path / "f.txt"
    real = os.replace
    calls = []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("locked")
        return real(src, dst)

    monkeypatch.setattr(fsutil.os, "replace", flaky)
    monkeypatch.setattr(fsutil.time, "sleep", lambda s: None)
    fsutil.atomic_write_text(target, "ciao")
    assert target.read_text(encoding="utf-8") == "ciao"
    assert len(calls) == 3
    assert [p.name for p in tmp_path.iterdir()] == ["f.txt"]


def test_scrittura_atomica_con_blocco_permanente_fallisce_e_ripulisce(tmp_path, monkeypatch):
    target = tmp_path / "f.txt"
    target.write_text("vecchio", encoding="utf-8")
    calls = []

    def locked(src, dst):
        calls.append(1)
        raise PermissionError("locked")

    monkeypatch.setattr(fsutil.os, "replace", locked)
    monkeypatch.setattr(fsutil.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        fsutil.atomic_write_text(target, "nuovo")
    assert len(calls) == 5
    assert target.read_text(encoding="utf-8") == "vecchio"
    assert [p.name for p in tmp_path.iterdir()] == ["f.txt"]
