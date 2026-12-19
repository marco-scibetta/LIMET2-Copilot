"""T87 - Italian wording of the dashboard doctor report."""

from __future__ import annotations

from limet2.dashboard import doctor_it


def test_translate_known_text_keeps_captured_values():
    assert doctor_it.translate("C:\\x is not writable") == "C:\\x non è scrivibile"
    assert doctor_it.translate("running, /readyz answers (1.20.4)") == "in esecuzione, /readyz risponde (1.20.4)"
    assert doctor_it.translate("project alfa") == "progetto alfa"
    assert doctor_it.translate("limet2-copilot is not in the installed plugins") == "limet2-copilot non è tra i plugin installati"
    assert doctor_it.translate("install it from the marketplace") == "installalo dal marketplace"


def test_translate_unknown_or_partial_text_stays_english():
    assert doctor_it.translate("something never seen") == "something never seen"
    assert doctor_it.translate("prefix project alfa") == "prefix project alfa"
    assert doctor_it.translate("") == ""


def test_localize_titles_causes_remedies_and_does_not_mutate():
    report = {"summary": "x", "checks": [
        {"id": "data-dir", "title": "Data folder", "status": "error", "cause": "C:\\x is not writable", "remedy": "fix the folder permissions", "command": "cmd"},
        {"id": "qdrant", "title": "Qdrant", "status": "ok", "cause": "unknown text", "remedy": None},
    ]}
    out = doctor_it.localize(report)
    first, second = out["checks"]
    assert first["title"] == "Cartella dati" and first["remedy"] == "correggi i permessi della cartella"
    assert first["command"] == "cmd" and first["status"] == "error" and out["summary"] == "x"
    assert second["title"] == "Qdrant" and second["cause"] == "unknown text" and second["remedy"] is None
    assert report["checks"][0]["title"] == "Data folder"
