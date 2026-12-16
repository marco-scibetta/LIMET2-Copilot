"""Tests for tools/update_qdrant_lock.py (U14, TST-13). The real network call is not tested here."""

import importlib.util
import json
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "update_qdrant_lock.py"

CINQUE = {
    "windows-x86_64": "qdrant-x86_64-pc-windows-msvc.zip",
    "linux-x86_64": "qdrant-x86_64-unknown-linux-musl.tar.gz",
    "linux-aarch64": "qdrant-aarch64-unknown-linux-musl.tar.gz",
    "macos-x86_64": "qdrant-x86_64-apple-darwin.tar.gz",
    "macos-aarch64": "qdrant-aarch64-apple-darwin.tar.gz",
}


def _carica():
    spec = importlib.util.spec_from_file_location("update_qdrant_lock", STRUMENTO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _release(versione="1.2.3", escludi=(), digest=None):
    """Simulated GitHub answer: the five wanted assets plus noise (gnu build, deb, AppImage)."""
    assets = [
        {"name": nome, "digest": digest or f"sha256:{i:064x}"}
        for i, nome in enumerate(CINQUE.values(), start=1)
        if nome not in escludi
    ]
    assets += [
        {"name": "qdrant-x86_64-unknown-linux-gnu.tar.gz", "digest": f"sha256:{99:064x}"},
        {"name": "qdrant_1.2.3-1_amd64.deb", "digest": f"sha256:{98:064x}"},
        {"name": "qdrant-x86_64.AppImage", "digest": f"sha256:{97:064x}"},
    ]
    return {"tag_name": f"v{versione}", "assets": assets}


def test_genera_cinque_asset():
    strumento = _carica()
    lock = strumento.build_lock("1.2.3", _release())
    assert lock["version"] == "1.2.3"
    assert {k: v["name"] for k, v in lock["assets"].items()} == CINQUE
    assert lock["assets"]["linux-x86_64"]["sha256"] == f"{2:064x}"
    # The rendered text is valid JSON and round-trips.
    assert json.loads(strumento.render(lock)) == lock


def test_asset_mancante():
    strumento = _carica()
    with pytest.raises(strumento.LockError, match="qdrant-aarch64-apple-darwin"):
        strumento.build_lock("1.2.3", _release(escludi=[CINQUE["macos-aarch64"]]))


def test_digest_non_valido():
    strumento = _carica()
    with pytest.raises(strumento.LockError, match="digest"):
        strumento.build_lock("1.2.3", _release(digest="sha256:abc"))


def test_release_diversa_dalla_versione():
    strumento = _carica()
    with pytest.raises(strumento.LockError, match="v1.2.4"):
        strumento.build_lock("1.2.4", _release(versione="1.2.3"))


def test_scrive_file_da_release_salvata(tmp_path):
    strumento = _carica()
    release = tmp_path / "release.json"
    release.write_text(json.dumps(_release()), encoding="utf-8")
    uscita = tmp_path / "qdrant.lock"
    assert strumento.main(["1.2.3", "--release-file", str(release), "--output", str(uscita)]) == 0
    assert json.loads(uscita.read_text(encoding="utf-8"))["version"] == "1.2.3"
    # Failure leaves the existing file untouched.
    uscita.write_text("vecchio", encoding="utf-8")
    assert strumento.main(["9.9.9", "--release-file", str(release), "--output", str(uscita)]) == 1
    assert uscita.read_text(encoding="utf-8") == "vecchio"
