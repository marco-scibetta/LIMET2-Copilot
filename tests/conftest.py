"""Shared fixtures and hooks for the AMB-02 test environment (SPEC-ambienti-ci AC-01..AC-04)."""

import os
import sys
import uuid
import warnings
from pathlib import Path

import pytest

# Tests must not leave bytecode behind, neither here nor in the plugin tree (RM-06).
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

QUI = Path(__file__).resolve().parent
RADICE_PLUGIN = QUI.parent / "plugins" / "limet2-copilot"
sys.path.insert(0, str(QUI / "fixtures"))

import amb02  # noqa: E402

SERVIZI = ("qdrant", "postgres", "ollama", "copilot")
_DISPONIBILITA: dict[str, tuple[bool, str]] = {}


def _in_ci() -> bool:
    return os.environ.get("LIMET2_CI") == "1"


def _disponibile(servizio: str) -> tuple[bool, str]:
    if servizio not in _DISPONIBILITA:
        _DISPONIBILITA[servizio] = amb02.servizio_disponibile(servizio)
    return _DISPONIBILITA[servizio]


def pytest_runtest_setup(item):
    """Skip a marked test when its service is missing; in CI a missing qdrant/postgres is an error."""
    for servizio in SERVIZI:
        if item.get_closest_marker(servizio) is None:
            continue
        ok, motivo = _disponibile(servizio)
        if ok:
            continue
        if _in_ci() and servizio in amb02.SERVIZI_CHE_FALLISCONO_IN_CI:
            pytest.fail(f"CI: servizio obbligatorio assente ({servizio}): {motivo}", pytrace=False)
        pytest.skip(motivo)


# --- identity of the run ------------------------------------------------------


@pytest.fixture(scope="session")
def run_id() -> str:
    return uuid.uuid4().hex[:8]


# --- isolated home -------------------------------------------------------------


@pytest.fixture
def limet2_home_tmp(tmp_path) -> Path:
    """Temp home whose name has spaces and a non-ASCII character (AC-01)."""
    casa = tmp_path / "casa limet2 è"
    casa.mkdir()
    return casa


@pytest.fixture
def albero_plugin_invariato():
    """Fail the test if anything under the plugin folder was created, changed or removed (RM-06)."""
    prima = amb02.impronta_albero(RADICE_PLUGIN)
    yield RADICE_PLUGIN
    righe = amb02.differenze_albero(prima, amb02.impronta_albero(RADICE_PLUGIN))
    if righe:
        pytest.fail("la cartella del plugin è cambiata durante il test:\n" + "\n".join(righe), pytrace=False)


@pytest.fixture(autouse=True)
def no_real_qdrant_spawn(monkeypatch):
    """The sessionStart hook must never start a real detached Qdrant starter from a test."""
    try:
        from limet2.hooks import qdrant_start
    except ImportError:
        return
    monkeypatch.setattr(qdrant_start, "spawn", lambda home: None)


# --- Qdrant protection ---------------------------------------------------------


@pytest.fixture(scope="session", autouse=True)
def snapshot_collection(request):
    """Guard the real collections: names and point counts must be identical at the end (AC-02).

    Lazy: it only runs when a selected test is marked qdrant and Qdrant answers.
    """
    usa_qdrant = any(item.get_closest_marker("qdrant") for item in request.session.items)
    if not usa_qdrant or not _disponibile("qdrant")[0]:
        yield None
        return
    http = amb02.nuovo_http()
    try:
        snapshot = amb02.Snapshot.scatta(http, amb02.url_qdrant())
        yield snapshot
        righe = snapshot.differenze(http)
    finally:
        http.close()
    if righe:
        pytest.fail("collection esistenti modificate dalla sessione di test:\n" + "\n".join(righe), pytrace=False)


@pytest.fixture(scope="session")
def qdrant_test_client(run_id, snapshot_collection):
    """Protected client: it only touches ``CRB_l2c_test_<run>_*``. Cleans up at the end of the session."""
    client = amb02.QdrantTestClient(amb02.url_qdrant(), run_id)
    avanzi = client.avanzi_di_altre_sessioni()
    if avanzi:
        warnings.warn(f"collection di test di sessioni precedenti ancora presenti: {', '.join(avanzi)}")
    yield client
    try:
        client.pulisci()
    finally:
        client.chiudi()


# --- fake Ollama ---------------------------------------------------------------


@pytest.fixture
def fake_ollama():
    from fake_ollama import FakeOllama

    server = FakeOllama().start()
    yield server
    server.stop()


# --- fake Qdrant ---------------------------------------------------------------


@pytest.fixture
def fake_qdrant():
    from fake_qdrant import FakeQdrant

    server = FakeQdrant().start()
    yield server
    server.stop()
