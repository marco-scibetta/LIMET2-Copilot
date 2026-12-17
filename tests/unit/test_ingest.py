"""Incremental ingest against fake Qdrant and fake Ollama (T24: U130, U131, U150…U171 and friends)."""

import json
import math
import os
from pathlib import Path

import pytest

from fake_ollama import vettore
from limet2 import convert, embed, home as home_mod, ingest as ing, qdrant, registry
from limet2.ingest import IngestError, chunk, chunk_id, chunk_ids

DIM = 8
GEMMA_DOC = "title: none | text: "


def parola(i: int, k: int, tag: str = "p") -> str:
    return f"{tag}{i}w{k}"


def paragrafo(i: int, parole: int = 60, tag: str = "p") -> str:
    return " ".join([f"{tag}{i}"] + [parola(i, k, tag) for k in range(parole - 1)])


def corpo(n: int, parole: int = 60, tag: str = "p") -> str:
    """``n`` paragraphs of ``parole`` unique words: each one is a chunk of its own."""
    return "\n\n".join(paragrafo(i, parole, tag) for i in range(n)) + "\n"


class Ambiente:
    def __init__(self, tmp_path: Path, fake_ollama, fake_qdrant, nome: str = "Prova"):
        fake_ollama.dimension = DIM
        self.ollama = fake_ollama
        self.qdrant = fake_qdrant
        self.home = tmp_path / "home"
        home_mod.ensure_dirs(home_mod.paths(self.home))
        self.root = tmp_path / "progetto"
        self.docs = self.root / "docs"
        self.docs.mkdir(parents=True)
        self.config = {
            "infra.ollama.url": fake_ollama.url,
            "infra.ollama.model": "embeddinggemma",
            "infra.ollama.dim": DIM,
            "infra.qdrant.url": fake_qdrant.url,
        }
        self.project = {"name": nome, "root": str(self.root), "docs": ["docs"]}
        self.slug = registry.slugify(nome)
        self.collection = qdrant.collection_name(self.slug)

    def scrivi(self, nome: str, testo: str) -> Path:
        percorso = self.docs / nome
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(testo, encoding="utf-8", newline="\n")
        return percorso

    def ingest(self, **kw):
        return ing.ingest(self.home, self.config, self.project, **kw)

    def estimate(self, **kw):
        return ing.estimate(self.home, self.config, self.project, **kw)

    def punti(self) -> dict:
        return self.qdrant.points(self.collection)

    def manifest(self):
        return ing.read_manifest(self.home, self.slug)

    def client(self) -> qdrant.Client:
        return qdrant.Client(self.qdrant.url)

    def richieste_ollama(self) -> int:
        return len(self.ollama.embed_bodies)

    def alberi(self) -> list[str]:
        return sorted(str(p.relative_to(self.home)) for p in self.home.rglob("*"))


@pytest.fixture(autouse=True)
def senza_attese(monkeypatch):
    monkeypatch.setattr(embed, "_sleep", lambda s: None)
    monkeypatch.setattr(qdrant, "_sleep", lambda s: None)


@pytest.fixture
def amb(tmp_path, fake_ollama, fake_qdrant):
    return Ambiente(tmp_path, fake_ollama, fake_qdrant)


# --- PR-04 -------------------------------------------------------------------------------


def test_sources_con_facet(amb):
    """U130: chunks per source come from the facet."""
    amb.scrivi("a.md", corpo(3, tag="a"))
    amb.scrivi("sub/b.md", corpo(5, tag="b"))
    amb.ingest()
    assert amb.client().sources(amb.collection) == {"docs/a.md": 3, "docs/sub/b.md": 5}


def test_indice_creato_a_ingest(amb):
    """U131: the ``source`` index is there after an ingest, also when the collection existed without it."""
    amb.scrivi("a.md", corpo(2))
    amb.ingest()
    assert "source" in amb.qdrant.collections[amb.collection]["indexes"]
    amb.qdrant.collections[amb.collection]["indexes"].clear()
    amb.ingest()
    assert "source" in amb.qdrant.collections[amb.collection]["indexes"]


# --- PR-06: chunking, id, payload, manifest ----------------------------------------------


def test_chunking():
    """U150: 100 words, overlap of 20 words, at most 150 words per chunk, nothing empty."""
    corti = "\n\n".join(" ".join([f"P{i}"] + ["x"] * 9) for i in range(1, 16))
    pezzi = chunk(corti)
    assert len(pezzi) == 2
    assert pezzi[0].startswith("P1 ") and pezzi[0].endswith("x") and "P10 " in pezzi[0] and "P11 " not in pezzi[0]
    assert pezzi[1].startswith("P10 ")  # the overlap: the last paragraph of the first chunk
    assert len(pezzi[1].split()) == 60

    lungo = " ".join(f"w{i}" for i in range(400))
    parti = chunk(lungo)
    assert [len(p.split()) for p in parti] == [150, 150, 100]

    assert chunk("") == [] and chunk("  \n\n \n\n") == []

    immagine = " ".join(f"w{i}" for i in range(100)) + "\n\n![](images/fig-1.png)"
    assert len(chunk(immagine)) == 1  # an image-only paragraph sticks to the text above


def test_id_occorrenza(amb):
    """U151: identical chunks of one file get different ids, also through the ingest."""
    assert len(set(chunk_ids("a.md", ["x", "x", "x", "y"]))) == 4
    uguale = paragrafo(1)
    amb.scrivi("a.md", f"{uguale}\n\n{uguale}\n")
    amb.ingest()
    assert len(amb.punti()) == 2
    risultato = amb.ingest()
    assert risultato.embedding == 0 and len(amb.punti()) == 2


def test_id_senza_percorso_assoluto(tmp_path, fake_ollama, fake_qdrant):
    """U152: the same relative file in two different roots has the same ids."""
    uno = Ambiente(tmp_path / "uno", fake_ollama, fake_qdrant, "Uno")
    due = Ambiente(tmp_path / "due", fake_ollama, fake_qdrant, "Due")
    for ambiente in (uno, due):
        ambiente.scrivi("a.md", corpo(4))
        ambiente.ingest()
    assert uno.root != due.root
    assert set(uno.punti()) == set(due.punti()) and len(uno.punti()) == 4


def test_payload_relativo_senza_prefisso(amb, tmp_path):
    """U153: ``source`` uses ``/`` and is relative to the root; the text has no prefix; images are relative."""
    testo = "# Titolo del file\n\nIntro con figura.\n\n![fig](images/figura-1.png)\n"
    amb.scrivi("sotto/cartella/a.md", testo)
    amb.ingest()
    (identificativo, punto), = amb.punti().items()
    payload = punto["payload"]
    assert payload["source"] == "docs/sotto/cartella/a.md"
    assert payload["text"] == testo.strip()
    assert payload["title"] == "Titolo del file"
    assert (payload["chunk_index"], payload["total_chunks"]) == (0, 1)
    assert payload["image_paths"] == ["prova/docs/sotto/cartella/a.md/images/figura-1.png"]
    assert payload["image_urls"] == ["http://127.0.0.1:8787/assets/prova/docs/sotto/cartella/a.md/images/figura-1.png"]
    assert payload["root"] == str(amb.root)
    assert punto["vector"] == vettore(GEMMA_DOC + payload["text"], DIM)
    senza_root = json.dumps({k: v for k, v in payload.items() if k != "root"})
    assert str(tmp_path) not in senza_root and "\\\\" not in senza_root
    assert identificativo == chunk_id("docs/sotto/cartella/a.md", payload["text"], 0)


def test_url_immagini_usano_la_porta_della_dashboard(amb):
    amb.config["general.dashboard.port"] = 9001
    amb.scrivi("con spazio.md", "Testo\n\n![x](images/f#1.png)\n")
    amb.ingest()
    (punto,) = amb.punti().values()
    assert punto["payload"]["image_urls"] == ["http://127.0.0.1:9001/assets/prova/docs/con%20spazio.md/images/f%231.png"]
    assert punto["payload"]["image_paths"] == ["prova/docs/con spazio.md/images/f#1.png"]


def test_titolo():
    assert ing.title_of("intro\n\n# Primo\n\n# Secondo", "docs/x.md") == "Primo"
    assert ing.title_of("```\n# commento\n```\n\ntesto", "docs/nome file.md") == "nome file"
    assert ing.title_of("#senza spazio\n", "docs/z.txt") == "z"
    assert ing.title_of("## Sottotitolo\n", "docs/z.txt") == "z"


def test_manifest_rotto_vale_assente(amb):
    """U154: a missing, broken or incomplete manifest counts as absent and the ingest goes on."""
    assert amb.manifest() is None
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    valido = amb.manifest()
    assert valido and valido["sources"]["docs/a.md"]["chunks"] == 3
    percorso = home_mod.paths(amb.home).cache_manifests / f"{amb.slug}.json"
    for contenuto in ("{rotto", "[]", json.dumps({**valido, "version": 2}), json.dumps({"version": 1}),
                      json.dumps({**valido, "sources": {"x": {"sha256": 1, "chunks": 2}}})):
        percorso.write_text(contenuto, encoding="utf-8")
        assert amb.manifest() is None
        risultato = amb.ingest()
        assert risultato.embedding == 0 and not risultato.errori  # the ids are already in the collection
        assert amb.manifest()["sources"]["docs/a.md"]["chunks"] == 3


def test_id_63_bit():
    """U155: positive and below 2**63, and the formula of DC-04."""
    import hashlib

    ids = [chunk_id(f"docs/f{i}.md", f"testo {i}", i % 3) for i in range(500)]
    assert all(0 <= i < 2**63 for i in ids) and len(set(ids)) == 500
    attesa = int.from_bytes(
        hashlib.sha256(f"s.md\0{hashlib.sha256('t'.encode()).hexdigest()}\x001".encode()).digest()[:8], "big"
    ) & (2**63 - 1)
    assert chunk_id("s.md", "t", 1) == attesa


# --- PR-07: ingest -----------------------------------------------------------------------


def test_reindex_invariato_zero_embedding(amb, monkeypatch):
    """U156 (RF-50 d): a second run without changes converts nothing and embeds nothing."""
    amb.scrivi("a.md", corpo(10, tag="a"))
    amb.scrivi("b.md", corpo(4, tag="b"))
    primo = amb.ingest()
    assert (primo.files, primo.embedding, primo.chunks_nuovi) == (2, 14, 14)
    richieste = amb.richieste_ollama()

    def vietato(*a, **k):
        raise AssertionError("conversione non attesa")

    monkeypatch.setattr(convert, "to_markdown", vietato)
    secondo = amb.ingest()
    assert secondo.embedding == 0 and secondo.chunks_nuovi == 0 and secondo.chunks_riusati == 14
    assert not secondo.errori and [m for _, m in secondo.saltati] == ["invariato", "invariato"]
    assert amb.richieste_ollama() == richieste


def test_file_invariato_ma_collection_svuotata_si_reindicizza(amb):
    """The collection is the source of truth: a manifest that says "done" is not enough."""
    amb.scrivi("a.md", corpo(6))
    amb.ingest()
    amb.qdrant.collections[amb.collection]["points"].clear()
    risultato = amb.ingest()
    assert risultato.embedding == 6 and len(amb.punti()) == 6


def test_un_paragrafo_al_massimo_5_embedding(amb):
    """U157: one paragraph edited without changing the length of the text, in 100 chunks."""
    percorso = amb.scrivi("grande.md", corpo(100))
    amb.ingest()
    prima = len(percorso.read_text(encoding="utf-8"))
    percorso.write_text(percorso.read_text(encoding="utf-8").replace("p37w5 ", "p37w9 "), encoding="utf-8", newline="\n")
    assert len(percorso.read_text(encoding="utf-8")) == prima
    risultato = amb.ingest()
    assert 1 <= risultato.embedding <= 5
    assert (risultato.chunks_nuovi, risultato.chunks_riusati, risultato.chunks_cancellati) == (1, 99, 1)
    assert len(amb.punti()) == 100


def test_inserimento_id_stabili(amb):
    """U158: a paragraph added in the middle keeps the ids of the others; only ``chunk_index`` changes."""
    percorso = amb.scrivi("a.md", corpo(10))
    amb.ingest()
    prima = {i: p["payload"]["text"] for i, p in amb.punti().items()}
    paragrafi = percorso.read_text(encoding="utf-8").strip().split("\n\n")
    paragrafi.insert(5, paragrafo(99, tag="nuovo"))
    percorso.write_text("\n\n".join(paragrafi) + "\n", encoding="utf-8", newline="\n")
    risultato = amb.ingest()
    assert (risultato.embedding, risultato.chunks_riusati, risultato.chunks_cancellati) == (1, 10, 0)
    dopo = amb.punti()
    assert set(prima) < set(dopo) and len(dopo) == 11
    for identificativo, testo in prima.items():
        assert dopo[identificativo]["payload"]["text"] == testo
    indici = sorted((p["payload"]["chunk_index"], p["payload"]["total_chunks"]) for p in dopo.values())
    assert indici == [(i, 11) for i in range(11)]


def test_inserimento_all_inizio_ricalcola_i_successivi(amb):
    """DC-14: with fixed windows, an insertion at the start moves the boundaries and the next chunks are recomputed."""
    percorso = amb.scrivi("a.md", corpo(12, parole=30))
    amb.ingest()
    assert len(amb.punti()) == 4
    percorso.write_text(paragrafo(99, parole=30, tag="nuovo") + "\n\n" + percorso.read_text(encoding="utf-8"),
                        encoding="utf-8", newline="\n")
    risultato = amb.ingest()
    assert risultato.embedding == 5 and risultato.chunks_riusati == 0 and risultato.chunks_cancellati == 4
    assert len(amb.punti()) == 5


def test_force_ricalcola_tutto(amb):
    """U159: ``force`` rewrites everything, also what is unchanged, and leaves no leftovers."""
    amb.scrivi("a.md", corpo(7))
    amb.ingest()
    richieste = amb.richieste_ollama()
    risultato = amb.ingest(force=True)
    assert (risultato.embedding, risultato.chunks_nuovi, risultato.chunks_riusati) == (7, 7, 0)
    assert amb.richieste_ollama() == richieste + 1 and len(amb.punti()) == 7


def test_bug_40_upsert_256(amb):
    """U160 (BUG-40): a file of 2,000 chunks goes in with upserts of at most 256 points."""
    amb.scrivi("enorme.md", corpo(2000))
    risultato = amb.ingest()
    assert not risultato.errori and risultato.embedding == 2000
    assert sum(amb.qdrant.upsert_sizes) == 2000 and max(amb.qdrant.upsert_sizes) <= 256
    assert len(amb.punti()) == 2000


def test_bug_39_lotti_32(amb):
    """U161 (BUG-39): every request to Ollama has at most 32 texts."""
    amb.scrivi("enorme.md", corpo(2000))
    amb.ingest()
    dimensioni = [len(x) for x in amb.ollama.embed_inputs()]
    assert max(dimensioni) == 32 and sum(dimensioni) == 2000


def test_bug_04_prune_root(amb):
    """U162 (BUG-04): ``prune_root`` deletes only the points of another root; points without ``root`` stay."""
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    cliente = amb.client()
    vettore_uno = [0.1] * DIM
    cliente.upsert(amb.collection, [
        {"id": 1, "vector": vettore_uno, "payload": {"text": "vecchio", "source": "docs/vecchio.md", "root": "Z:\\altra"}},
        {"id": 2, "vector": vettore_uno, "payload": {"text": "vecchio 2", "source": "docs/vecchio.md", "root": "Z:\\altra"}},
        {"id": 3, "vector": vettore_uno, "payload": {"text": "senza", "source": "docs/senza.md"}},
    ])
    amb.ingest()
    assert {1, 2, 3} <= set(amb.punti())  # without prune_root nothing is touched
    risultato = amb.ingest(prune_root=str(amb.root))
    assert risultato.chunks_cancellati == 2
    assert {1, 2}.isdisjoint(amb.punti()) and 3 in amb.punti() and len(amb.punti()) == 4


def test_root_diversa_si_aggiorna_sui_file_cambiati(amb, tmp_path):
    """A moved project: the ids do not depend on the root and the payload ``root`` follows the file."""
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    nuova = tmp_path / "spostato"
    (nuova / "docs").mkdir(parents=True)
    (nuova / "docs" / "a.md").write_text(corpo(3) + "\n" + paragrafo(99, tag="x") + "\n", encoding="utf-8", newline="\n")
    amb.project = {**amb.project, "root": str(nuova)}
    amb.ingest(prune_root=str(nuova))
    assert {p["payload"]["root"] for p in amb.punti().values()} == {str(nuova)}
    assert len(amb.punti()) == 4


def test_prune_cancella_le_sorgenti_non_piu_su_disco(amb):
    """``prune`` removes the sources that left the docs folders, with their points, manifest entry and assets."""
    amb.scrivi("a.md", corpo(3, tag="a"))
    vecchio = amb.scrivi("b.md", corpo(4, tag="b"))
    amb.ingest()
    vecchio.unlink()
    senza = amb.ingest()
    assert len(amb.punti()) == 7 and senza.chunks_cancellati == 0
    con = amb.ingest(prune=True)
    assert con.chunks_cancellati == 4 and len(amb.punti()) == 3
    assert "docs/b.md" not in amb.manifest()["sources"]
    assert not (home_mod.paths(amb.home).assets / "prova" / "docs" / "b.md").exists()
    assert (home_mod.paths(amb.home).assets / "prova" / "docs" / "a.md" / "document.md").exists()


def test_prune_senza_file_non_cancella_tutto(amb):
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    (amb.docs / "a.md").unlink()
    with pytest.raises(IngestError, match="prune"):
        amb.ingest(prune=True)
    assert len(amb.punti()) == 3


def test_modello_cambiato_senza_force(amb):
    """U163: a changed model, dimension or prefix without ``force``: ``IngestError`` before any request."""
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    qdrant_prima, ollama_prima = len(amb.qdrant.requests), len(amb.ollama.requests)
    for chiave, valore in (("infra.ollama.model", "nomic-embed-text"), ("infra.ollama.dim", 16),
                           ("cerebro.embedding.document_prefix", "doc: ")):
        config = {**amb.config, chiave: valore}
        with pytest.raises(IngestError, match="--force"):
            ing.ingest(amb.home, config, amb.project)
        with pytest.raises(IngestError, match="--force"):
            ing.estimate(amb.home, config, amb.project)
    assert (len(amb.qdrant.requests), len(amb.ollama.requests)) == (qdrant_prima, ollama_prima)


def test_modello_cambiato_con_force(amb):
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    amb.config["infra.ollama.model"] = "nomic-embed-text"
    risultato = amb.ingest(force=True)
    assert not risultato.errori and amb.manifest()["model"] == "nomic-embed-text"
    assert amb.ingest().embedding == 0  # the new header is the reference now


def test_dimensione_diversa_dalla_collection_non_cancella(amb):
    """The vector size of an existing collection differs: error with the manual remedy, no DELETE."""
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    amb.config["infra.ollama.dim"] = 16
    amb.ollama.dimension = 16
    with pytest.raises(IngestError, match=f"cancella {amb.collection} a mano"):
        amb.ingest(force=True)
    assert not [r for r in amb.qdrant.requests if r[0] == "DELETE"] and len(amb.punti()) == 3


def test_intestazione_aggiornata_solo_a_fine_corsa_senza_errori(amb):
    """``force`` interrupted by an error leaves the old header, so the next run still asks for ``force``."""
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    amb.config["infra.ollama.model"] = "nomic-embed-text"
    amb.ollama.inject_embed(500, times=50)
    guasto = amb.ingest(force=True)
    assert guasto.errori and amb.manifest()["model"] == "embeddinggemma"
    with pytest.raises(IngestError, match="--force"):
        amb.ingest()


def test_conversione_fallita_non_ferma(amb):
    """U164: a file that cannot be converted is reported; the others are indexed and the manifest skips it."""
    amb.scrivi("a.md", corpo(3, tag="a"))
    (amb.docs / "rotto.pdf").write_bytes(b"questo non e' un pdf")
    amb.scrivi("z.md", corpo(2, tag="z"))
    risultato = amb.ingest()
    assert len(risultato.errori) == 1 and risultato.errori[0].startswith("docs/rotto.pdf: ")
    assert risultato.embedding == 5 and len(amb.punti()) == 5
    assert set(amb.manifest()["sources"]) == {"docs/a.md", "docs/z.md"}
    assert risultato.files == 3


def test_errore_qdrant_su_un_file_non_ferma_gli_altri(amb):
    amb.scrivi("a.md", corpo(2, tag="a"))
    amb.scrivi("b.md", corpo(2, tag="b"))
    amb.qdrant.inject("/points", 400, times=1, method="PUT")
    risultato = amb.ingest()
    assert len(risultato.errori) == 1 and risultato.errori[0].startswith("docs/a.md: ")
    assert set(amb.manifest()["sources"]) == {"docs/b.md"}
    assert amb.ingest().errori == []


def test_docs_vuoto_errore(amb):
    """U165: empty or missing docs and a missing root are clear errors, not an empty success."""
    for progetto in ({**amb.project, "docs": []}, {**amb.project, "docs": ["non-esiste"]},
                     {**amb.project, "root": str(amb.root / "manca")}):
        with pytest.raises(IngestError):
            ing.ingest(amb.home, amb.config, progetto)
    assert not amb.qdrant.collections


def test_ripresa_idempotente(amb):
    """U166: Ollama fails in the middle of a file; the new run resumes without duplicates."""
    amb.scrivi("lungo.md", corpo(600))
    amb.ollama.inject_embed(500, times=embed.RETRIES + 1, after=9)
    primo = amb.ingest()
    assert len(primo.errori) == 1 and primo.embedding == 256 and len(amb.punti()) == 256
    assert "docs/lungo.md" not in amb.manifest()["sources"]
    secondo = amb.ingest()
    assert not secondo.errori and secondo.embedding == 344 and secondo.chunks_riusati == 256
    assert len(amb.punti()) == 600 and amb.client().count(amb.collection) == 600
    assert amb.ingest().embedding == 0


def test_formati_non_supportati_e_cartelle_escluse(amb):
    amb.scrivi("a.md", corpo(2))
    amb.scrivi(".obsidian/x.md", corpo(2, tag="o"))
    amb.scrivi("_templates/t.md", corpo(2, tag="t"))
    amb.scrivi("immagine.png", "non testo")
    amb.project = {**amb.project, "docs": ["docs", "docs/immagine.png"]}
    risultato = amb.ingest()
    assert {p["payload"]["source"] for p in amb.punti().values()} == {"docs/a.md"}
    assert [(s, m.split(":")[0]) for s, m in risultato.saltati] == [("immagine.png", "formato non supportato")]
    assert risultato.files == 1


def test_progetto_dal_registry_e_progress(amb):
    """``project`` can be a slug of the registry; the callback sees start, files and end."""
    amb.scrivi("a.md", corpo(3))
    registry.add(amb.home, amb.project)
    eventi = []
    risultato = ing.ingest(amb.home, amb.config, amb.slug, progress=lambda e, d: eventi.append((e, d)))
    assert risultato.embedding == 3
    nomi = [e for e, _ in eventi]
    assert nomi[0] == "inizio" and nomi[-1] == "fine" and "file" in nomi and "embedding" in nomi
    with pytest.raises(IngestError, match="sconosciuto"):
        ing.ingest(amb.home, amb.config, "altro")


def test_scrive_solo_nei_percorsi_previsti(amb):
    amb.scrivi("a.md", corpo(3))
    amb.ingest()
    file = [p.relative_to(amb.home).as_posix() for p in amb.home.rglob("*") if p.is_file()]
    assert file and all(f.startswith("assets/prova/") or f == "cache/manifests/prova.json" for f in file)
    assert set(os.listdir(amb.root)) == {"docs"} and set(os.listdir(amb.docs)) == {"a.md"}


# --- PR-08: estimate ---------------------------------------------------------------------


def test_stima_da_manifest(amb):
    """U167: minutes = chunks / rate, rounded up (3,600 chunks at 2.0 chunk/s = 30 minutes)."""
    amb.scrivi("grande.md", corpo(3600, parole=30))
    ing.write_manifest(amb.home, amb.slug, {**ing._header(amb.config), "rate": 2.0, "sources": {}})
    stima = amb.estimate()
    assert stima == ing.Estimate(1200, 2.0, 10, "manifest")  # 30-word paragraphs: three per chunk
    amb.scrivi("grande.md", corpo(3600, parole=60))
    stima = amb.estimate()
    assert (stima.chunks, stima.minutes, stima.fonte) == (3600, 30, "manifest")
    ing.write_manifest(amb.home, amb.slug, {**ing._header(amb.config), "rate": 0.5, "sources": {}})
    assert amb.estimate().minutes == math.ceil(3600 / 0.5 / 60)
    amb.scrivi("grande.md", corpo(100))
    ing.write_manifest(amb.home, amb.slug, {**ing._header(amb.config), "rate": 1.0, "sources": {}})
    assert amb.estimate().minutes == 2  # 100 s: rounded up to whole minutes


def test_stima_sconosciuta(amb):
    """U168: without a saved rate ``minutes`` is ``None``."""
    amb.scrivi("a.md", corpo(5))
    stima = amb.estimate()
    assert (stima.chunks, stima.chunk_per_s, stima.minutes, stima.fonte) == (5, None, None, "sconosciuta")
    for rate in (0, -1, "veloce", True):
        ing.write_manifest(amb.home, amb.slug, {**ing._header(amb.config), "rate": rate, "sources": {}})
        assert amb.estimate().fonte == "sconosciuta"


def test_stima_non_scrive(amb):
    """U169: no call to Ollama, no write to Qdrant, nothing new in the home folder."""
    amb.scrivi("a.md", corpo(4))
    amb.scrivi("b.html", "<html><body><h1>Titolo</h1><p>Un paragrafo di prova.</p></body></html>")
    amb.ingest()
    amb.scrivi("c.md", corpo(3, tag="c"))
    amb.scrivi("a.md", corpo(4) + "\n\nin piu\n")
    home_prima, ollama_prima = amb.alberi(), len(amb.ollama.requests)
    qdrant_prima = len(amb.qdrant.requests)
    stima = amb.estimate()
    assert stima.chunks == 4 and len(amb.ollama.requests) == ollama_prima and amb.alberi() == home_prima
    nuove = amb.qdrant.requests[qdrant_prima:]
    assert nuove and all(m in ("GET", "POST") for m, _ in nuove)
    assert not [p for _, p in nuove if p.endswith(("/points/delete", "/points/batch", "/points/payload"))]
    assert amb.estimate(force=True).chunks == 8  # a.md 4, b.html 1, c.md 3
    assert len(amb.punti()) == 5  # nothing changed in the collection


@pytest.mark.parametrize("quanti, salvato", [(31, False), (32, True)])
def test_rate_salvato_solo_con_32_embedding(amb, quanti, salvato):
    """U170: a sample under 32 embeddings does not update the rate."""
    amb.scrivi("a.md", corpo(quanti))
    amb.ingest()
    assert (amb.manifest()["rate"] is not None) is salvato


def test_rate_non_cambia_con_un_campione_piccolo(amb):
    percorso = amb.scrivi("a.md", corpo(50))
    amb.ingest()
    rate = amb.manifest()["rate"]
    assert isinstance(rate, float) and rate > 0
    percorso.write_text(percorso.read_text(encoding="utf-8").replace("p7w5 ", "p7w9 "), encoding="utf-8", newline="\n")
    assert amb.ingest().embedding == 1
    assert amb.manifest()["rate"] == rate


def test_stima_incrementale_conta_mancanti(amb):
    """U171: the estimate counts the chunks to compute, not the whole corpus."""
    percorso = amb.scrivi("a.md", corpo(50))
    amb.scrivi("b.md", corpo(30, tag="b"))
    amb.ingest()
    assert amb.estimate().chunks == 0 and amb.estimate().minutes is not None
    testo = percorso.read_text(encoding="utf-8").replace("p7w5 ", "p7w9 ").replace("p8w5 ", "p8w9 ")
    percorso.write_text(testo, encoding="utf-8", newline="\n")
    assert amb.estimate().chunks == 2
    assert amb.estimate(force=True).chunks == 80


def test_stima_su_collection_inesistente(amb):
    amb.scrivi("a.md", corpo(5))
    assert amb.estimate().chunks == 5 and not amb.qdrant.collections


def test_stima_zero_chunk_senza_rate(amb):
    amb.scrivi("a.md", corpo(2))
    amb.ingest()
    stima = amb.estimate()
    assert (stima.chunks, stima.minutes) == (0, 0)
