"""AMB-02 test support: protected Qdrant client, collection snapshot, plugin tree fingerprint (AC-02, AC-03).

Used by ``tests/conftest.py``. The tests must never write to the user's real collections:
the client checks every name before any network call.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import httpx

PREFISSO = "CRB_l2c_test_"
URL_QDRANT_DEFAULT = "http://localhost:6333"
URL_OLLAMA_DEFAULT = "http://127.0.0.1:11434"
SERVIZI_CHE_FALLISCONO_IN_CI = ("qdrant", "postgres")
TIMEOUT = 5.0


PROTETTE = (
    "CRB_cosmo_bpmn_kit",
    "CRB_csi_cosmo",
    "CRB_helios",
    "CRB_mudeopenbtcet",
    "CRB_mudeopensrvet",
    "CRB_mudeopensrvetsuap",
    "project_docs",
    "CRB_limet2_copilot",
)


class ProtectedCollectionError(Exception):
    """A test asked to touch a collection that is not one of its own."""


def url_qdrant() -> str:
    return os.environ.get("LIMET2_TEST_QDRANT_URL", URL_QDRANT_DEFAULT).rstrip("/")


def url_ollama() -> str:
    return os.environ.get("LIMET2_TEST_OLLAMA_URL", URL_OLLAMA_DEFAULT).rstrip("/")


def nuovo_http(timeout: float = TIMEOUT) -> httpx.Client:
    # Local services: never through the user's proxy.
    return httpx.Client(timeout=timeout, trust_env=False)


def _risponde(url: str, percorso: str) -> bool:
    try:
        with nuovo_http(2.0) as http:
            return http.get(url + percorso).status_code == 200
    except httpx.HTTPError:
        return False


def _postgres_raggiungibile() -> bool:
    import socket

    valore = os.environ.get("LIMET2_TEST_POSTGRES_URL")
    if not valore:
        return False
    analizzato = urllib.parse.urlsplit(valore)
    try:
        with socket.create_connection((analizzato.hostname or "127.0.0.1", analizzato.port or 5432), timeout=2.0):
            return True
    except OSError:
        return False


def servizio_disponibile(nome: str) -> tuple[bool, str]:
    """Return (available, reason when not)."""
    if nome == "qdrant":
        url = url_qdrant()
        return _risponde(url, "/collections"), f"Qdrant non raggiungibile su {url}"
    if nome == "ollama":
        url = url_ollama()
        return _risponde(url, "/api/version"), f"Ollama non raggiungibile su {url}"
    if nome == "copilot":
        return shutil.which("copilot") is not None, "Copilot CLI non trovata nel PATH"
    if nome == "postgres":
        return _postgres_raggiungibile(), "nessun PostgreSQL di prova (variabile LIMET2_TEST_POSTGRES_URL)"
    raise ValueError(f"servizio sconosciuto: {nome}")


# --- protected client ----------------------------------------------------------


class QdrantTestClient:
    """Qdrant REST client that only accepts ``CRB_l2c_test_<run>_<suffix>`` names."""

    def __init__(self, url: str, run_id: str, http: httpx.Client | None = None):
        self.url = url.rstrip("/")
        self.run_id = run_id
        self._http = http or nuovo_http()
        self._propria = re.compile(rf"^{PREFISSO}{re.escape(run_id)}_[a-z0-9_]+$")

    def controlla_nome(self, nome: str) -> str:
        if not self._propria.fullmatch(nome):
            raise ProtectedCollectionError(
                f"collection '{nome}' non ammessa: i test usano solo {PREFISSO}{self.run_id}_*"
            )
        return nome

    def _percorso(self, nome: str, resto: str = "") -> str:
        return f"{self.url}/collections/{urllib.parse.quote(self.controlla_nome(nome), safe='')}{resto}"

    def crea(self, nome: str, dimensione: int = 4) -> None:
        r = self._http.put(self._percorso(nome), json={"vectors": {"size": dimensione, "distance": "Cosine"}})
        r.raise_for_status()

    def inserisci(self, nome: str, quanti: int, dimensione: int = 4) -> None:
        punti = [{"id": i, "vector": [0.1] * dimensione} for i in range(1, quanti + 1)]
        r = self._http.put(self._percorso(nome, "/points?wait=true"), json={"points": punti})
        r.raise_for_status()

    def conteggio(self, nome: str) -> int:
        r = self._http.post(self._percorso(nome, "/points/count"), json={"exact": True})
        r.raise_for_status()
        return r.json()["result"]["count"]

    def esiste(self, nome: str) -> bool:
        return self._http.get(self._percorso(nome)).status_code == 200

    def elimina(self, nome: str) -> None:
        r = self._http.delete(self._percorso(nome))
        r.raise_for_status()

    def _nomi_con_prefisso(self) -> list[str]:
        r = self._http.get(f"{self.url}/collections")
        r.raise_for_status()
        nomi = [c["name"] for c in r.json()["result"]["collections"]]
        return [n for n in nomi if n.startswith(PREFISSO)]

    def avanzi_di_altre_sessioni(self) -> list[str]:
        return [n for n in self._nomi_con_prefisso() if not self._propria.fullmatch(n)]

    def pulisci(self) -> list[str]:
        """Delete only this session's collections. Return their names."""
        proprie = [n for n in self._nomi_con_prefisso() if self._propria.fullmatch(n)]
        for nome in proprie:
            self.elimina(nome)
        return proprie

    def chiudi(self) -> None:
        self._http.close()


# --- snapshot of the other collections (AC-02) ---------------------------------


def leggi_collezioni(http: httpx.Client, url: str) -> dict[str, int | None]:
    """Name -> point count for every collection that is not a test collection."""
    url = url.rstrip("/")
    r = http.get(f"{url}/collections")
    r.raise_for_status()
    nomi = [c["name"] for c in r.json()["result"]["collections"] if not c["name"].startswith(PREFISSO)]
    conteggi: dict[str, int | None] = {}
    for nome in nomi:
        dettaglio = http.get(f"{url}/collections/{urllib.parse.quote(nome, safe='')}")
        if dettaglio.status_code == 404:  # removed between the two calls: the comparison reports it
            continue
        dettaglio.raise_for_status()
        conteggi[nome] = dettaglio.json()["result"].get("points_count")
    return conteggi


def differenze(prima: dict[str, int | None], dopo: dict[str, int | None]) -> list[str]:
    righe = []
    for nome in sorted(prima.keys() | dopo.keys()):
        if nome not in dopo:
            righe.append(f"{nome}: sparita (prima {prima[nome]} punti)")
        elif nome not in prima:
            righe.append(f"{nome}: comparsa (ora {dopo[nome]} punti)")
        elif prima[nome] != dopo[nome]:
            righe.append(f"{nome}: {prima[nome]} punti prima, {dopo[nome]} dopo")
    return righe


@dataclass
class Snapshot:
    url: str
    prima: dict[str, int | None]

    @classmethod
    def scatta(cls, http: httpx.Client, url: str) -> "Snapshot":
        return cls(url, leggi_collezioni(http, url))

    def differenze(self, http: httpx.Client) -> list[str]:
        return differenze(self.prima, leggi_collezioni(http, self.url))


# --- isolated pytest session for tests that test the test environment -----------

QUI = Path(__file__).resolve().parent


def lancia_pytest_isolato(cartella: Path, sorgente: str, env_extra: dict[str, str], *extra: str):
    """Run ``sorgente`` as a test in ``cartella`` with a copy of pytest.ini, conftest.py and this module."""
    import subprocess
    import sys

    for nome, origine in (("pytest.ini", QUI.parent / "pytest.ini"), ("conftest.py", QUI / "conftest.py"), ("amb02.py", QUI / "amb02.py")):
        shutil.copy(origine, cartella / nome)
    (cartella / "test_prova.py").write_text(sorgente, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("LIMET2_")}
    env.update({"PYTHONDONTWRITEBYTECODE": "1", **env_extra})
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", *extra, "test_prova.py"],
        cwd=cartella,
        capture_output=True,
        text=True,
        env=env,
    )


# --- plugin tree fingerprint (RM-06) -------------------------------------------


def impronta_albero(radice: Path) -> dict[str, str]:
    """Relative path -> SHA-256 for every file under ``radice``."""
    impronte = {}
    for file in sorted(p for p in radice.rglob("*") if p.is_file()):
        impronte[file.relative_to(radice).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return impronte


def differenze_albero(prima: dict[str, str], dopo: dict[str, str]) -> list[str]:
    righe = [f"creato: {p}" for p in sorted(dopo.keys() - prima.keys())]
    righe += [f"cancellato: {p}" for p in sorted(prima.keys() - dopo.keys())]
    righe += [f"modificato: {p}" for p in sorted(p for p in prima.keys() & dopo.keys() if prima[p] != dopo[p])]
    return righe
