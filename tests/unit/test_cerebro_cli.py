"""Tests of the command line ``cerebro.py`` (SPEC-cerebro-prestazioni PR-09, PR-08)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from limet2 import cerebro_cli as cli
from limet2 import embed, home as home_mod, ingest as ing, qdrant, registry

DIM = 8
COLLEZIONE = "CRB_p"


def paragrafo(i: int, tag: str, parole: int = 60) -> str:
    return " ".join([f"{tag}{i}"] + [f"{tag}{i}w{k}" for k in range(parole - 1)])


def corpo(n: int, tag: str) -> str:
    return "\n\n".join(paragrafo(i, tag) for i in range(n)) + "\n"


CONFIG_YAML = """\
infra:
  qdrant:
    url: {qdrant}
    managed: false
  ollama:
    url: {ollama}
    model: embeddinggemma
    dim: 8
cerebro:
  embedding:
    document_prefix: "X: "
    query_prefix: "X: "
"""


class Terminale(io.StringIO):
    """A standard input that is a terminal and answers with the given text."""

    def isatty(self) -> bool:
        return True


class Ambiente:
    def __init__(self, tmp_path: Path, fake_ollama, fake_qdrant, monkeypatch):
        fake_ollama.dimension = DIM
        self.tmp, self.ollama, self.qdrant = tmp_path, fake_ollama, fake_qdrant
        self.home = tmp_path / "home"
        home_mod.ensure_dirs(home_mod.paths(self.home))
        monkeypatch.setenv("LIMET2_HOME", str(self.home))
        self.scrivi_config(fake_ollama.url)
        self.avvii = 0

    def scrivi_config(self, ollama_url: str, extra: str = "") -> None:
        testo = CONFIG_YAML.format(qdrant=self.qdrant.url, ollama=ollama_url) + extra
        home_mod.paths(self.home).config.write_text(testo, encoding="utf-8", newline="\n")

    def progetto(self, nome: str = "p", n: int = 4, linked: tuple[str, ...] = ()) -> Path:
        root = self.tmp / f"root_{nome}"
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "a.md").write_text(corpo(n, nome), encoding="utf-8", newline="\n")
        registry.add(self.home, {"name": nome, "root": str(root), "docs": ["docs"], "linked": list(linked)})
        return root

    def avvio(self, home, config, force=False):
        self.avvii += 1

    def esegui(self, *argv: str, stdin=None, cwd=None, ensure=None) -> int:
        return cli.main(
            list(argv),
            environ={},
            cwd=cwd or self.tmp,
            stdin=stdin or io.StringIO(),
            ensure_running=ensure or self.avvio,
        )

    def manifest_bytes(self, slug: str = "p") -> bytes | None:
        percorso = home_mod.paths(self.home).cache_manifests / f"{slug}.json"
        return percorso.read_bytes() if percorso.exists() else None

    def imposta_rate(self, rate: float, slug: str = "p") -> None:
        manifest = ing.read_manifest(self.home, slug)
        manifest["rate"] = rate
        ing.write_manifest(self.home, slug, manifest)


@pytest.fixture(autouse=True)
def senza_attese(monkeypatch):
    monkeypatch.setattr(embed, "_sleep", lambda s: None)
    monkeypatch.setattr(qdrant, "_sleep", lambda s: None)


@pytest.fixture
def amb(tmp_path, fake_ollama, fake_qdrant, monkeypatch):
    return Ambiente(tmp_path, fake_ollama, fake_qdrant, monkeypatch)


# --- projects ------------------------------------------------------------------------------


def test_projects_add(amb, capsys):
    """U180: the registry has the project; the docs default to ``docs``; linked must exist."""
    root = amb.tmp / "radice"
    (root / "docs").mkdir(parents=True)
    assert amb.esegui("projects", "add", "Mio Progetto", "--root", str(root)) == 0
    assert "mio_progetto" in capsys.readouterr().out
    voce = registry.load(amb.home)["mio_progetto"]
    assert voce["root"] == str(root) and voce["docs"] == ["docs"]
    assert amb.esegui("projects", "add", "altro", "--root", str(root), "--docs", "docs", "--linked", "mio_progetto", "--json") == 0
    dati = json.loads(capsys.readouterr().out)
    assert dati == {"slug": "altro", "root": str(root), "docs": ["docs"], "collection": "CRB_altro"}
    assert registry.load(amb.home)["altro"]["linked"] == ["mio_progetto"]


def test_projects_add_senza_docs_avverte(amb, capsys):
    root = amb.tmp / "senza_docs"
    root.mkdir()
    assert amb.esegui("projects", "add", "x", "--root", str(root)) == 0
    fuori = capsys.readouterr()
    assert "nessuna cartella docs" in fuori.err and registry.load(amb.home)["x"]["docs"] == []


def test_projects_add_errori_exit_2(amb, capsys):
    """U186: a root that does not exist, a duplicate slug and an unknown link are usage errors."""
    assert amb.esegui("projects", "add", "x", "--root", str(amb.tmp / "non_esiste")) == 2
    assert "non è una cartella" in capsys.readouterr().err
    assert registry.load(amb.home) == {}
    root = amb.progetto("p")
    assert amb.esegui("projects", "add", "p", "--root", str(root)) == 2
    assert "duplicato" in capsys.readouterr().err
    assert amb.esegui("projects", "add", "q", "--root", str(root), "--linked", "zzz") == 2
    assert "zzz" in capsys.readouterr().err
    assert list(registry.load(amb.home)) == ["p"]


def test_projects_list(amb, capsys):
    assert amb.esegui("projects", "list") == 0
    assert "Nessun progetto registrato" in capsys.readouterr().out
    amb.progetto("alfa")
    amb.progetto("beta", linked=("alfa",))
    assert amb.esegui("projects", "list", "--json") == 0
    righe = json.loads(capsys.readouterr().out)["projects"]
    assert [r["slug"] for r in righe] == ["alfa", "beta"]
    assert righe[1]["linked"] == ["alfa"] and righe[0]["collection"] == "CRB_alfa"
    assert amb.esegui("projects", "list") == 0
    assert "beta" in capsys.readouterr().out


def test_projects_list_mostra_il_flag_analyze(amb, capsys):
    """U474-U475: the flag is read from the registry (true only for a real ``true``) and shown in both formats."""
    radice_si = amb.progetto("si")
    amb.progetto("no")
    registry.remove(amb.home, "si")
    registry.add(amb.home, {"name": "si", "root": str(radice_si), "docs": ["docs"], "analyze": True})
    assert amb.esegui("projects", "list", "--json") == 0
    righe = {r["slug"]: r for r in json.loads(capsys.readouterr().out)["projects"]}
    assert righe["si"]["analyze"] is True and righe["no"]["analyze"] is False
    assert amb.esegui("projects", "list") == 0
    testo = {r.split()[0]: r for r in capsys.readouterr().out.splitlines()}
    assert "analyze: sì" in testo["si"] and "analyze: sì" not in testo["no"]


def test_remove_non_cancella_collection(amb, capsys):
    """U185: the entry goes, the Qdrant collection and the documents stay, and the output says so."""
    root = amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    capsys.readouterr()
    assert amb.esegui("projects", "remove", "p") == 0
    assert "non sono stati toccati" in capsys.readouterr().out and COLLEZIONE in amb.qdrant.collections
    assert registry.load(amb.home) == {} and (root / "docs" / "a.md").is_file()
    assert amb.qdrant.points(COLLEZIONE)
    assert amb.esegui("projects", "remove", "p") == 2


# --- ingest --------------------------------------------------------------------------------


def test_ingest_riepilogo(amb, capsys):
    """U181: file, chunks and seconds; a second run reuses everything."""
    amb.progetto("p", n=4)
    assert amb.esegui("ingest", "p") == 0
    fuori = capsys.readouterr()
    assert "1 file" in fuori.out and "chunk nuovi 4" in fuori.out and " s" in fuori.out
    assert "indicizzato docs/a.md (4 chunk, 4 nuovi)" in fuori.err
    assert len(amb.qdrant.points(COLLEZIONE)) == 4 and amb.avvii == 1
    assert amb.esegui("ingest", "p", "--json") == 0
    dati = json.loads(capsys.readouterr().out)
    assert dati["embedding"] == 0 and dati["files"] == 1 and dati["errori"] == []


def test_ingest_errore_su_un_file_exit_1(amb, capsys):
    root = amb.progetto("p")
    (root / "docs" / "rotto.pdf").write_bytes(b"non e' un pdf")
    assert amb.esegui("ingest", "p") == 1
    fuori = capsys.readouterr()
    assert "Errore: docs/rotto.pdf" in fuori.err
    assert len(amb.qdrant.points(COLLEZIONE)) == 4  # the other file is indexed


def test_slug_sconosciuto_exit_2(amb, capsys):
    """U183: the message lists the registered slugs, for every command; nothing is started."""
    amb.progetto("alfa")
    amb.progetto("beta")
    for comando in (["ingest", "zzz"], ["count", "zzz"], ["sources", "zzz"], ["search", "zzz", "domanda"]):
        assert amb.esegui(*comando) == 2
        err = capsys.readouterr().err
        assert "zzz" in err and "alfa" in err and "beta" in err
    assert amb.avvii == 0 and amb.qdrant.collections == {}


def test_progetto_dalla_cartella_corrente(amb, capsys):
    root = amb.progetto("p")
    assert amb.esegui("ingest", cwd=root / "docs") == 0
    assert "p: 1 file" in capsys.readouterr().out
    assert amb.esegui("search", paragrafo(1, "p"), "--json", cwd=root) == 0
    assert json.loads(capsys.readouterr().out)["project"] == "p"
    assert amb.esegui("count", cwd=amb.tmp) == 2  # not inside any registered root
    assert "nessun progetto registrato per" in capsys.readouterr().err


def test_ollama_spento_exit_3(amb, capsys):
    """U184: Ollama down is exit 3 with the remedy, before any write."""
    amb.progetto("p")
    amb.scrivi_config("http://127.0.0.1:1")
    for comando in (["ingest", "p"], ["search", "p", "domanda"]):
        assert amb.esegui(*comando) == 3
        assert "ollama serve" in capsys.readouterr().err
    assert amb.qdrant.collections == {} and amb.manifest_bytes() is None


def test_qdrant_non_disponibile_exit_3(amb, capsys):
    amb.progetto("p")

    def giu(home, config, force=False):
        raise qdrant.QdrantError("nessuna risposta su 127.0.0.1:6433")

    for comando in (["ingest", "p"], ["search", "p", "x"], ["count", "p"], ["sources", "p"]):
        assert amb.esegui(*comando, ensure=giu) == 3
        assert "Qdrant non disponibile" in capsys.readouterr().err


def test_opzioni_ingest_passate(amb, monkeypatch):
    amb.progetto("p")
    viste = {}

    def finto(home, config, project, **kw):
        viste.update(kw, project=project)
        return ing.IngestResult()

    monkeypatch.setattr(ing, "ingest", finto)
    assert amb.esegui("ingest", "p", "--prune", "--prune-root", "C:/vecchia") == 0
    assert viste["prune"] is True and viste["prune_root"] == "C:/vecchia" and viste["force"] is False
    assert viste["project"] == "p"


def test_modello_cambiato_exit_1(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.scrivi_config(amb.ollama.url, "")
    manifest = ing.read_manifest(amb.home, "p")
    manifest["model"] = "altro-modello"
    ing.write_manifest(amb.home, "p", manifest)
    capsys.readouterr()
    assert amb.esegui("ingest", "p") == 1
    assert "--force" in capsys.readouterr().err


# --- stima e conferma del re-index completo (PR-08) -----------------------------------------


def _scritture(amb):
    return (
        {k: dict(v) for k, v in amb.qdrant.points(COLLEZIONE).items()},
        list(amb.qdrant.upsert_sizes),
        amb.manifest_bytes(),
        len(amb.ollama.embed_inputs()),
    )


def test_force_senza_tty_exit_4(amb, capsys):
    """U172: over the threshold, without a terminal and without --yes: exit 4 and nothing written."""
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(0.001)
    prima = _scritture(amb)
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force") == 4
    err = capsys.readouterr().err
    assert "4 chunk" in err and "min" in err and "--yes" in err and "nessun terminale" in err
    assert _scritture(amb) == prima


def test_force_con_yes_procede(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(0.001)
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force", "--yes") == 0
    assert "Re-index completo: 4 chunk" in capsys.readouterr().err
    assert len(amb.ollama.embed_inputs()) > 1  # recalculated: more than the first run


def test_force_sotto_soglia_non_chiede(amb, capsys):
    """100 chunks (here: a fast rate) do not ask: no terminal needed."""
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(1000.0)
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force") == 0
    assert "Re-index completo" not in capsys.readouterr().err


def test_force_con_terminale_risponde(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(0.001)
    prima = _scritture(amb)
    assert amb.esegui("ingest", "p", "--force", stdin=Terminale("n\n")) == 4
    assert "Annullato" in capsys.readouterr().err and _scritture(amb) == prima
    assert amb.esegui("ingest", "p", "--force", stdin=Terminale("")) == 4  # end of input is a no
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force", stdin=Terminale("sì\n")) == 0
    assert "Continuare?" in capsys.readouterr().err


def test_force_rate_sconosciuta_soglia_sui_chunk(amb, capsys, monkeypatch):
    """No rate in the manifest: the time is unknown and the number of chunks decides."""
    amb.progetto("p", n=4)
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(None)
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force") == 0  # 4 chunks: below 1.000
    monkeypatch.setattr(cli, "UNKNOWN_RATE_CHUNKS", 3)
    amb.imposta_rate(None)
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force") == 4
    assert "tempo non noto" in capsys.readouterr().err


def test_force_mostra_il_processore(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    amb.imposta_rate(0.001)
    amb.ollama.ps_models = [{"name": "embeddinggemma:latest", "size": 1000, "size_vram": 1000}]
    capsys.readouterr()
    assert amb.esegui("ingest", "p", "--force") == 4
    assert "processore: GPU" in capsys.readouterr().err
    amb.ollama.ps_models = [{"name": "embeddinggemma:latest", "size": 1000, "size_vram": 0}]
    assert amb.esegui("ingest", "p", "--force") == 4
    assert "processore: CPU" in capsys.readouterr().err


def test_progress_misura_il_ritmo(capsys):
    """The embedding line shows the measured rate and the time left, at most every 10 s."""
    tempo = [0.0]
    progress = cli._Progress(clock=lambda: tempo[0])
    progress("embedding", {"fatti": 32, "totali": 2000, "secondi": 16.0, "source": "a", "indice": 1, "totale": 1})
    riga = capsys.readouterr().err
    assert "32/2000" in riga and "2.0 chunk/s" in riga and "16 min" in riga and "misura" in riga
    tempo[0] = 5.0
    progress("embedding", {"fatti": 64, "totali": 2000, "secondi": 32.0, "source": "a", "indice": 1, "totale": 1})
    assert capsys.readouterr().err == ""
    tempo[0] = 11.0
    progress("embedding", {"fatti": 96, "totali": 2000, "secondi": 48.0, "source": "a", "indice": 1, "totale": 1})
    assert "96/2000" in capsys.readouterr().err
    tempo[0] = 30.0
    progress("embedding", {"fatti": 10, "totali": 99, "secondi": 1.0, "source": "a", "indice": 1, "totale": 1})
    assert capsys.readouterr().err == ""  # small files print nothing, even after the pause


def test_force_esattamente_alla_soglia_non_chiede(amb, capsys, monkeypatch):
    """The confirmation is asked above ``confirm_minutes``, not at it."""
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    capsys.readouterr()
    for minuti, atteso in ((10, 0), (11, 4)):
        monkeypatch.setattr(ing, "estimate", lambda *a, _m=minuti, **k: ing.Estimate(100, 1.0, _m, "manifest"))
        assert amb.esegui("ingest", "p", "--force") == atteso
        capsys.readouterr()


# --- search, count, sources ------------------------------------------------------------------


def test_search_json(amb, capsys):
    """U182: ``results`` and ``errors``, linked projects included, without paths on disk."""
    amb.progetto("alfa")
    amb.progetto("beta", linked=("alfa",))
    assert amb.esegui("ingest", "alfa") == 0 and amb.esegui("ingest", "beta") == 0
    capsys.readouterr()
    assert amb.esegui("search", "beta", paragrafo(2, "alfa"), "--json") == 0
    dati = json.loads(capsys.readouterr().out)
    assert dati["project"] == "beta" and dati["errors"] == []
    assert dati["results"][0]["project"] == "alfa" and dati["results"][0]["chunk_index"] == 2
    assert amb.esegui("search", "beta", paragrafo(2, "alfa"), "--json", "--no-linked") == 0
    assert {r["project"] for r in json.loads(capsys.readouterr().out)["results"]} == {"beta"}
    assert amb.esegui("search", "beta", "x", "--json", "--limit", "2") == 0
    assert len(json.loads(capsys.readouterr().out)["results"]) == 2


def test_search_testo(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("ingest", "p") == 0
    capsys.readouterr()
    assert amb.esegui("search", "p", paragrafo(1, "p")) == 0
    out = capsys.readouterr().out
    assert "[1.0000] p: docs/a.md (chunk 1/4)" in out and "p1w0" in out


def test_search_uso_errato_exit_2(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("search", "p", "x", "--limit", "0") == 2
    assert amb.esegui("search", "p", "x", "--limit", "21") == 2
    assert amb.esegui("search", "p", "  ") == 2
    assert amb.esegui("search", "p", "una", "domanda") == 2
    assert "tra virgolette" in capsys.readouterr().err
    assert amb.esegui("search") == 2 and amb.esegui() == 2 and amb.esegui("foo") == 2
    assert amb.avvii == 0


def test_search_senza_indice_exit_1(amb, capsys):
    amb.progetto("p")
    assert amb.esegui("search", "p", "x") == 1
    assert "nessun indice per p" in capsys.readouterr().err


def test_count_e_sources(amb, capsys):
    amb.progetto("p", n=4)
    root = amb.tmp / "root_p"
    (root / "docs" / "b.md").write_text(corpo(2, "b"), encoding="utf-8", newline="\n")
    assert amb.esegui("ingest", "p") == 0
    capsys.readouterr()
    assert amb.esegui("count", "p") == 0
    assert capsys.readouterr().out.strip() == "p: 6 chunk"
    assert amb.esegui("count", "p", "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"project": "p", "collection": COLLEZIONE, "points": 6}
    assert amb.esegui("sources", "p") == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].split() == ["4", "docs/a.md"] and out[1].split() == ["2", "docs/b.md"] and out[2] == "2 sorgenti"
    assert amb.esegui("sources", "p", "--json") == 0
    dati = json.loads(capsys.readouterr().out)
    assert dati["sources"] == [{"source": "docs/a.md", "chunks": 4}, {"source": "docs/b.md", "chunks": 2}]


def test_count_senza_indice_exit_1(amb, capsys):
    amb.progetto("p")
    for comando in ("count", "sources"):
        assert amb.esegui(comando, "p") == 1
        assert "nessun indice per p" in capsys.readouterr().err


# --- home e segreti --------------------------------------------------------------------------


def test_home_non_valida_exit_2(amb, monkeypatch, capsys):
    monkeypatch.setenv("LIMET2_HOME", "relativo")
    assert amb.esegui("projects", "list") == 2
    assert "relativo" in capsys.readouterr().err


def test_config_non_valida_exit_1(amb, capsys):
    amb.progetto("p")
    home_mod.paths(amb.home).config.write_text("infra: [1\n", encoding="utf-8")
    assert amb.esegui("ingest", "p") == 1
    assert capsys.readouterr().err.strip()


def test_nessuna_scrittura_fuori_dal_previsto(amb):
    """Only the collection, ``assets/<slug>`` and the manifest change (no config, no registry)."""
    amb.progetto("p")
    paths = home_mod.paths(amb.home)
    prima = (paths.config.read_bytes(), paths.projects.read_bytes())
    assert amb.esegui("ingest", "p") == 0 and amb.esegui("search", "p", "x") == 0
    assert (paths.config.read_bytes(), paths.projects.read_bytes()) == prima
