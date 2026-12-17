"""GF-02: marcatore della versione Graphify per progetto (U125…U128)."""

import json
from pathlib import Path

import pytest

from limet2 import graph, home as home_mod


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    home_mod.ensure_dirs(home_mod.paths(h))
    return h


def ambiente(home, versione="0.9.32"):
    dati = {"plugin_version": "0.1.0", "python": "3.12.8"}
    if versione is not None:
        dati["graphify"] = versione
    home_mod.paths(home).venv_marker.write_text(json.dumps(dati), encoding="utf-8")


def test_percorsi(home, tmp_path):
    assert graph.marker_path(home, "my_app") == home / "cache" / "graphify" / "my_app.json"
    assert graph.graph_json(tmp_path / "r") == tmp_path / "r" / "graphify-out" / "graph.json"


def test_marcatore_aggiornato(home, tmp_path):
    ambiente(home)
    grafo = tmp_path / "r" / "graphify-out" / "graph.json"
    percorso = graph.write_marker(home, "alfa", "0.9.32", grafo)
    assert percorso == graph.marker_path(home, "alfa")
    dati = json.loads(percorso.read_text(encoding="utf-8"))
    assert set(dati) == {"graphify", "graph", "updated"}
    assert dati["graphify"] == "0.9.32" and dati["graph"] == str(grafo) and "T" in dati["updated"]
    assert graph.read_marker(home, "alfa") == dati
    assert graph.is_stale(home, "alfa") is False
    assert not [p for p in percorso.parent.iterdir() if p.name != "alfa.json"]  # no temporary file left


def test_marcatore_versione_diversa(home, tmp_path):
    ambiente(home, "0.9.32")
    graph.write_marker(home, "alfa", "0.9.31", tmp_path / "g.json")
    assert graph.is_stale(home, "alfa") is True
    ambiente(home, "0.9.31")
    assert graph.is_stale(home, "alfa") is False


def test_marcatore_assente(home):
    ambiente(home)
    assert graph.read_marker(home, "alfa") is None
    assert graph.is_stale(home, "alfa") is True


@pytest.mark.parametrize(
    "contenuto",
    ["{rotto", "", "[]", '"testo"', '{"graphify": "0.9.32"}', '{"graphify": 1, "graph": "g", "updated": "u"}'],
)
def test_marcatore_json_rotto(home, contenuto):
    ambiente(home)
    graph.marker_path(home, "alfa").parent.mkdir(parents=True, exist_ok=True)
    graph.marker_path(home, "alfa").write_text(contenuto, encoding="utf-8")
    assert graph.read_marker(home, "alfa") is None
    assert graph.is_stale(home, "alfa") is True


@pytest.mark.parametrize("slug", ["my.app", "..", "../x", "a/b", "a\\b", "", "Alfa", "a b", None, 5])
def test_slug_con_punti(home, slug):
    with pytest.raises(graph.GraphError):
        graph.marker_path(home, slug)
    with pytest.raises(graph.GraphError):
        graph.write_marker(home, slug, "0.9.32", "g.json")
    with pytest.raises(graph.GraphError):
        graph.is_stale(home, slug)
    assert not (home / "cache" / "x.json").exists()


@pytest.mark.parametrize("versione", [None, ""])
def test_ambiente_senza_versione_vale_vecchio(home, tmp_path, versione):
    graph.write_marker(home, "alfa", "0.9.32", tmp_path / "g.json")
    ambiente(home, versione)
    assert graph.environment_version(home) is None
    assert graph.is_stale(home, "alfa") is True


def test_ambiente_assente_o_rotto(home, tmp_path):
    graph.write_marker(home, "alfa", "0.9.32", tmp_path / "g.json")
    assert graph.is_stale(home, "alfa") is True
    home_mod.paths(home).venv_marker.write_text("{rotto", encoding="utf-8")
    assert graph.environment_version(home) is None and graph.is_stale(home, "alfa") is True


def test_scrittura_crea_la_cartella_e_sostituisce(tmp_path):
    h = tmp_path / "nuova"  # no folders at all
    graph.write_marker(h, "alfa", "0.9.31", "a.json")
    graph.write_marker(h, "alfa", "0.9.32", "b.json")
    assert graph.read_marker(h, "alfa")["graphify"] == "0.9.32"
    assert graph.read_marker(h, "alfa")["graph"] == "b.json"


def test_scrittura_fallita_non_tocca_il_vecchio(home, tmp_path, monkeypatch):
    graph.write_marker(home, "alfa", "0.9.31", "a.json")

    def rotta(path, text, prepare=None):
        raise OSError("disco pieno")

    monkeypatch.setattr(graph.fsutil, "atomic_write_text", rotta)
    with pytest.raises(OSError):
        graph.write_marker(home, "alfa", "0.9.32", "b.json")
    assert graph.read_marker(home, "alfa")["graphify"] == "0.9.31"
