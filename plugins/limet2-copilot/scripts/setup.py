"""LIMET2-Copilot setup: base (ST-03, ST-04, ST-05).

Run with ``uv run --no-project --no-config --managed-python --python 3.12 setup.py``.
Standard library only, plus the stdlib-only modules ``limet2.home`` and
``limet2.qdrant_ctl``: it runs before any virtual environment exists.

Steps are ``Step`` objects with ``check(ctx)`` (read only) and ``apply(ctx)``. External
commands and HTTP go through ``ctx.run`` and ``ctx.http`` so tests can replace them.
This module holds S1 (prerequisites), S2 (folders, lock, log), S3 (uv sync), S4
(Graphify check and environment marker), S5 (native Qdrant), S6 (Ollama and the
embedding model), S7 (config.yaml and projects.json) and S8 (summary). S1, S5 and S6
read a few keys of ``config.yaml`` with a minimal reader (``leggi_infra``) because
PyYAML is not available yet; S7 runs ``limet2.config`` with the venv interpreter.

Modes: the full setup; ``--sync`` (S9: align Qdrant to the pinned version, with a
snapshot and rollback); ``--repair`` (R1 recreates the venv, R2 re-verifies the Qdrant
binary); ``--uninstall`` (removes the venv and the Qdrant binaries, keeps the data);
``--purge`` with ``--uninstall`` (also deletes ``LIMET2_HOME``, after a double
interactive confirmation).

Exit codes: 0 all steps OK; 1 at least one step in ERRORE; 2 invalid options or
environment; 3 another setup is running.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable, Mapping, Sequence
from urllib.parse import quote, urlparse

# The plugin folder must stay free of state (RM-06): no bytecode next to the sources.
sys.dont_write_bytecode = True

PLUGIN_DIR = Path(__file__).resolve().parents[1]
_LIB = str(PLUGIN_DIR / "lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

from limet2 import fsutil  # noqa: E402
from limet2 import home as home_mod  # noqa: E402
from limet2 import qdrant_ctl  # noqa: E402

OK = "OK"
DA_FARE = "DA FARE"
ERRORE = "ERRORE"
SALTATO = "SALTATO"

EXIT_OK, EXIT_ERRORE, EXIT_OPZIONI, EXIT_IN_CORSO = 0, 1, 2, 3

UV_MINIMO = (0, 9)
PORTA_QDRANT = 6433
PORTA_DASHBOARD = 8787
PORTA_MIN, PORTA_MAX = 1024, 65535
PYTHON_VERSIONE = "3.12"
GRAPHIFY_VERSIONE = "0.9.32"  # must match graphifyy in pyproject.toml
TIMEOUT_SYNC = 1800.0
TIMEOUT_DOWNLOAD = 900  # seconds, curl --max-time
QDRANT_REPO_URL = "https://github.com/qdrant/qdrant/releases/download"

OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_MODELLO = "embeddinggemma"
OLLAMA_DIM = 768
OLLAMA_VERSIONE_MINIMA = (0, 11, 10)  # embeddinggemma requires it [OLL-GEM]
TIMEOUT_HTTP = 10.0
TIMEOUT_EMBED = 120.0  # the first embedding loads the model
TIMEOUT_PULL = 120.0  # seconds without data from /api/pull
TIMEOUT_INSTALL_OLLAMA = 1800.0
ATTESA_OLLAMA = 90.0  # after the installer, until /api/tags answers
HOST_LOCALI = ("127.0.0.1", "localhost", "::1")
# Official commands [OLL-WIN] (download page of ollama.com) and [OLL-LNX]: shown text and argv.
COMANDI_OLLAMA = {
    "windows": (
        "irm https://ollama.com/install.ps1 | iex   (da PowerShell)",
        ("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://ollama.com/install.ps1 | iex"),
    ),
    "linux": (
        "curl -fsSL https://ollama.com/install.sh | sh",
        ("sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh"),
    ),
}
LINK_OLLAMA = "https://ollama.com/download"

LINK_UV = "https://docs.astral.sh/uv/getting-started/installation/"
LINK_GIT = "https://git-scm.com/downloads"

MODI = ("check", "sync", "repair", "uninstall")

_VARIABILI_TOLTE = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")
_PREFISSI_TOLTI = ("CONDA_", "QDRANT__")


class SetupInCorso(Exception):
    """Another setup holds ``setup.lock``."""

    def __init__(self, pid: int):
        super().__init__(f"setup già in corso (pid {pid})")
        self.pid = pid


@dataclass(frozen=True)
class Esito:
    stato: str
    messaggi: tuple[str, ...] = ()
    rimedi: tuple[str, ...] = ()
    avvisi: tuple[str, ...] = ()


@dataclass(frozen=True)
class Risultato:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass(frozen=True)
class Opzioni:
    modo: str | None = None
    purge: bool = False
    yes: bool = False
    qdrant_port: int | None = None
    confirm_model_download: bool = False


# --- options -------------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # exit code 2, message in Italian
        self.exit(EXIT_OPZIONI, f"{self.prog}: opzioni non valide: {message}\n")


def _porta(testo: str) -> int:
    try:
        valore = int(testo)
    except ValueError:
        raise argparse.ArgumentTypeError(f"porta non valida ({testo!r}): serve un numero") from None
    if not PORTA_MIN <= valore <= PORTA_MAX:
        raise argparse.ArgumentTypeError(f"porta {valore} rifiutata: l'intervallo ammesso è {PORTA_MIN}–{PORTA_MAX}")
    return valore


def analizza(argv: Sequence[str] | None = None) -> Opzioni:
    parser = _Parser(prog="setup.py", description="Setup di LIMET2-Copilot")
    gruppo = parser.add_mutually_exclusive_group()
    gruppo.add_argument("--check", dest="modo", action="store_const", const="check", help="mostra cosa farebbe, senza scrivere nulla")
    gruppo.add_argument("--sync", dest="modo", action="store_const", const="sync", help="riallinea l'ambiente al plugin")
    gruppo.add_argument("--repair", dest="modo", action="store_const", const="repair", help="ripara un ambiente guasto")
    gruppo.add_argument("--uninstall", dest="modo", action="store_const", const="uninstall", help="rimuove venv e binari")
    parser.add_argument("--purge", action="store_true", help="con --uninstall: rimuove anche i dati")
    parser.add_argument("--yes", action="store_true", help="non chiede conferme")
    parser.add_argument(
        "--confirm-model-download",
        action="store_true",
        help="conferma esplicita del download del modello Ollama mancante",
    )
    parser.add_argument("--qdrant-port", type=_porta, metavar="N", help=f"porta di Qdrant ({PORTA_MIN}-{PORTA_MAX})")
    args = parser.parse_args(argv)
    if args.purge and args.modo != "uninstall":
        parser.error("--purge si usa solo con --uninstall")
    return Opzioni(args.modo, args.purge, args.yes, args.qdrant_port, args.confirm_model_download)


# --- isolation (ST-03) ---------------------------------------------------------


def ambiente_figli(base: Mapping[str, str]) -> dict[str, str]:
    """Environment for child processes: no Python/conda/Qdrant overrides, proxies kept."""
    pulito = {}
    for nome, valore in base.items():
        maiuscolo = nome.upper()
        if maiuscolo in _VARIABILI_TOLTE or maiuscolo.startswith(_PREFISSI_TOLTI):
            continue
        pulito[nome] = valore
    pulito["PYTHONNOUSERSITE"] = "1"
    pulito["UV_NO_ENV_FILE"] = "1"
    return pulito


def esegui_comando(cmd: Sequence[str], env: Mapping[str, str] | None = None, timeout: float = 60.0) -> Risultato:
    """Run a command with the cleaned environment. A missing program gives returncode 127."""
    ambiente = ambiente_figli(os.environ if env is None else env)
    percorso = shutil.which(cmd[0], path=ambiente.get("PATH") or ambiente.get("Path"))
    if percorso is None:
        return Risultato(127, "", f"programma non trovato: {cmd[0]}")
    try:
        r = subprocess.run(
            [percorso, *cmd[1:]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=ambiente,
            timeout=timeout,
        )
    except FileNotFoundError:
        return Risultato(127, "", f"programma non trovato: {cmd[0]}")
    except (OSError, subprocess.SubprocessError) as e:
        return Risultato(126, "", f"{type(e).__name__}: {e}")
    return Risultato(r.returncode, r.stdout, r.stderr)


def _opener(url: str):
    """URL opener: the proxy settings of the user, except for loopback addresses (never proxied)."""
    import urllib.request

    try:
        host = urlparse(url).hostname
    except ValueError:
        host = None
    if host in HOST_LOCALI:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def richiesta_http(
    metodo: str, url: str, corpo: bytes | None = None, timeout: float = TIMEOUT_HTTP
) -> tuple[int, bytes] | None:
    """HTTP request to a local or external service. None if the service does not answer."""
    import urllib.error
    import urllib.request

    intestazioni = {"Content-Type": "application/json"} if corpo is not None else {}
    richiesta = urllib.request.Request(url, data=corpo, method=metodo, headers=intestazioni)
    try:
        with _opener(url).open(richiesta, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read()
        except Exception:
            return e.code, b""
    except Exception:
        return None


def scarica_modello(url: str, modello: str, avanza: Callable[[dict], None]) -> str | None:
    """``POST /api/pull`` streaming [OLL]. Calls ``avanza`` per event; returns None on success, else the error."""
    import urllib.error
    import urllib.request

    corpo = json.dumps({"model": modello, "stream": True}).encode("utf-8")
    richiesta = urllib.request.Request(
        f"{url}/api/pull", data=corpo, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with _opener(url).open(richiesta, timeout=TIMEOUT_PULL) as r:
            successo = False
            for riga in r:
                if not riga.strip():
                    continue
                try:
                    evento = json.loads(riga)
                except ValueError:
                    continue
                if not isinstance(evento, dict):
                    continue
                if evento.get("error"):
                    return str(evento["error"])
                avanza(evento)
                successo = successo or evento.get("status") == "success"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    return None if successo else "il download si è interrotto prima della fine"


def terminale_interattivo() -> bool:
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def esegui_installatore(cmd: Sequence[str]) -> int:
    """Run an installer with the terminal of the user (it may ask for a password). Returns its exit code."""
    try:
        return subprocess.run(list(cmd), env=ambiente_figli(os.environ), timeout=TIMEOUT_INSTALL_OLLAMA).returncode
    except FileNotFoundError:
        return 127
    except (OSError, subprocess.SubprocessError):
        return 126


# --- log -----------------------------------------------------------------------


class Log:
    """Writes to stdout and, once attached, to the log file. Lines before that are kept in memory."""

    def __init__(self, out=None):
        self._out = out
        self._file: Path | None = None
        self._buffer: list[str] = []

    def scrivi(self, testo: str = "") -> None:
        out = self._out or sys.stdout
        print(testo, file=out, flush=True)
        self._registra(testo)

    def solo_file(self, testo: str) -> None:
        self._registra(testo)

    def _registra(self, testo: str) -> None:
        riga = f"{datetime.now().isoformat(timespec='seconds')} {testo}"
        if self._file is None:
            self._buffer.append(riga)
            return
        with open(self._file, "a", encoding="utf-8") as f:
            f.write(riga + "\n")

    def collega(self, percorso: Path) -> None:
        self._file = percorso
        with open(percorso, "a", encoding="utf-8") as f:
            for riga in self._buffer:
                f.write(riga + "\n")
        self._buffer.clear()

    def scollega(self) -> None:
        """Stop writing to the log file (``--purge`` deletes the folder that holds it)."""
        self._file = None


@dataclass
class Ctx:
    paths: home_mod.HomePaths
    opts: Opzioni
    log: Log
    plugin_dir: Path = PLUGIN_DIR
    run: Callable[..., Risultato] = esegui_comando
    http: Callable[..., tuple[int, bytes] | None] = richiesta_http
    port_free: Callable[[int], bool] = qdrant_ctl.port_free
    pid_alive: Callable[[int], bool] = qdrant_ctl.process_alive
    system: str = field(default_factory=platform.system)
    machine: str = field(default_factory=platform.machine)
    lock_preso: bool = False
    # Interaction and slow operations of S6, replaced by the tests.
    interattivo: Callable[[], bool] = terminale_interattivo
    chiedi: Callable[[str], str] = input
    installa: Callable[[Sequence[str]], int] = esegui_installatore
    scarica: Callable[[str, str, Callable[[dict], None]], str | None] = scarica_modello
    trova: Callable[[str], str | None] = shutil.which
    attendi: Callable[[float], None] = time.sleep
    esiti: dict[str, tuple[str, "Esito"]] = field(default_factory=dict)  # id -> (title, outcome), for S8

    def infra(self) -> "Infra":
        """Effective Qdrant and dashboard settings, read again on every call (the file may appear during setup)."""
        return leggi_infra(self.paths.config, os.environ)

    def esegui(
        self, cmd: Sequence[str], extra_env: Mapping[str, str] | None = None, timeout: float | None = None
    ) -> Risultato:
        env = None if extra_env is None else {**os.environ, **extra_env}
        opzioni = {} if timeout is None else {"timeout": timeout}
        r = self.run(cmd, env, **opzioni)
        self.log.solo_file(f"$ {' '.join(cmd)} -> {r.returncode}")
        return r


# --- minimal config.yaml reader (DC-22) ----------------------------------------
#
# setup.py is stdlib only and runs before PyYAML exists, so S1 and S5 read the few keys
# they need with a small hand-written reader. It accepts an unambiguous subset of YAML:
# nested ``key: value`` mappings with space indentation, plain or simply quoted scalars,
# comments. Anything else on the path to these keys makes it ignore the whole file
# (defaults plus a warning): a wrong guess would start Qdrant with settings that differ
# from what the rest of the plugin reads with the real parser.

CHIAVI_INFRA = (
    "infra.qdrant.managed",
    "infra.qdrant.port",
    "infra.qdrant.url",
    "infra.ollama.url",
    "infra.ollama.model",
    "infra.ollama.dim",
    "general.dashboard.port",
)
_CHIAVI_CITABILI = ("infra.qdrant.url", "infra.ollama.url")  # keys whose value may be quoted
_PREFISSI_INFRA = {".".join(c.split(".")[:n]) for c in CHIAVI_INFRA for n in range(1, c.count(".") + 1)}
_VERO = ("true", "yes", "on")
_FALSO = ("false", "no", "off")
_VERO_ENV = (*_VERO, "1")  # same words as limet2.config for LIMET2_* variables
_FALSO_ENV = (*_FALSO, "0")
_RIGA_CHIAVE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*):(?:[ ]+(.*))?$")
_NON_CAPITO = object()


@dataclass(frozen=True)
class Infra:
    """Qdrant and dashboard settings as setup sees them (option, LIMET2_* variable, config.yaml)."""

    managed: bool = True
    port_config: int | None = None  # set explicitly in config.yaml or by a variable
    url_config: str | None = None
    dashboard_port: int = PORTA_DASHBOARD
    ollama_url: str = OLLAMA_URL
    ollama_model: str = OLLAMA_MODELLO
    ollama_dim: int = OLLAMA_DIM
    avvisi: tuple[str, ...] = ()
    errori: tuple[str, ...] = ()

    def porta(self, opzione: int | None) -> int:
        return opzione or self.port_config or PORTA_QDRANT

    def url(self, opzione: int | None) -> str:
        """URL of Qdrant: always local when managed, the configured one (or the default) when external."""
        if self.managed or not self.url_config:
            return f"http://127.0.0.1:{self.porta(opzione)}"
        return self.url_config


def _fine_valida(resto: str) -> bool:
    return not resto.strip() or (resto[0] in " \t" and resto.strip().startswith("#"))


def _valore_yaml(testo: str) -> tuple[str | None, bool] | None:
    """Value of a plain or simply quoted scalar as ``(text, quoted)``; None if it is not understood."""
    testo = testo.strip()
    if not testo or testo.startswith("#"):
        return None, False
    iniziale = testo[0]
    if iniziale == "'":
        pezzi: list[str] = []
        i = 1
        while i < len(testo):
            if testo[i] == "'":
                if testo[i + 1 : i + 2] == "'":
                    pezzi.append("'")
                    i += 2
                    continue
                return ("".join(pezzi), True) if _fine_valida(testo[i + 1 :]) else None
            pezzi.append(testo[i])
            i += 1
        return None
    if iniziale == '"':
        fine = testo.find('"', 1)
        if fine < 0 or "\\" in testo[:fine]:
            return None
        return (testo[1:fine], True) if _fine_valida(testo[fine + 1 :]) else None
    if iniziale in "&*!|>%@`{[" or testo.startswith(("- ", "? ")):
        return None
    semplice = re.split(r"\s#", testo, maxsplit=1)[0].strip()
    if ": " in semplice or semplice.endswith(":"):
        return None
    return semplice, False


def _scorri_yaml(testo: str) -> tuple[dict, str | None]:
    """Find the CHIAVI_INFRA values. Returns ``(found, problem)``; a problem means "ignore the file"."""
    pila: list[tuple[int, str]] = []
    visti: set[str] = set()
    trovati: dict = {}
    ultimo = 0
    con_chiavi = False
    for numero, grezza in enumerate(testo.splitlines(), 1):
        riga = grezza.rstrip()
        sostanza = riga.lstrip(" ")
        if not sostanza or sostanza.startswith("#") or sostanza in ("---", "..."):
            continue
        rientro = len(riga) - len(sostanza)
        if "\t" in riga[:rientro]:
            return {}, f"riga {numero}: tabulazione nel rientro"
        if sostanza.startswith("- ") or sostanza == "-":
            if not con_chiavi:
                return {}, f"riga {numero}: la radice non è una mappa"
            continue
        trovata = _RIGA_CHIAVE.match(sostanza)
        if trovata is None:
            if rientro > ultimo:  # continuation of a multi-line scalar
                continue
            return {}, f"riga {numero}: sintassi non gestita dal lettore minimo"
        chiave, resto = trovata.group(1), trovata.group(2)
        while pila and pila[-1][0] >= rientro:
            pila.pop()
        percorso = ".".join([k for _, k in pila] + [chiave])
        if percorso in visti:
            return {}, f"riga {numero}: chiave duplicata ({percorso})"
        visti.add(percorso)
        con_chiavi = True
        ultimo = rientro
        valore = (None, False) if resto is None else _valore_yaml(resto)
        if valore is None:
            if percorso in _PREFISSI_INFRA:
                return {}, f"riga {numero}: valore non gestito su {percorso}"
            if percorso in CHIAVI_INFRA:
                trovati[percorso] = _NON_CAPITO
            continue
        if valore == (None, False):
            pila.append((rientro, chiave))
        elif percorso in _PREFISSI_INFRA:
            return {}, f"riga {numero}: {percorso} dovrebbe essere una mappa"
        if percorso in CHIAVI_INFRA:
            trovati[percorso] = valore
    return trovati, None


def _porta_valida(valore: int) -> bool:
    return PORTA_MIN <= valore <= PORTA_MAX


def _da_file(chiave: str, trovato) -> object:
    """Typed value of a key read from the file, or ``_NON_CAPITO``."""
    if trovato is _NON_CAPITO:
        return _NON_CAPITO
    testo, citato = trovato
    if testo is None or citato and chiave not in _CHIAVI_CITABILI:
        return _NON_CAPITO
    if chiave == "infra.qdrant.managed":
        if testo.lower() in _VERO:
            return True
        return False if testo.lower() in _FALSO else _NON_CAPITO
    if chiave.endswith(".port"):
        if re.fullmatch(r"[+-]?\d+", testo) and _porta_valida(int(testo)):
            return int(testo)
        return _NON_CAPITO
    if chiave == "infra.ollama.dim":
        return int(testo) if re.fullmatch(r"\+?\d+", testo) and int(testo) > 0 else _NON_CAPITO
    if chiave == "infra.ollama.model":
        return testo.strip() or _NON_CAPITO
    return testo if _url_valido(testo) else _NON_CAPITO


def _url_valido(testo: str) -> bool:
    try:
        analizzato = urlparse(testo)
    except ValueError:
        return False
    return analizzato.scheme in ("http", "https") and bool(analizzato.netloc)


def _da_variabile(chiave: str, testo: str) -> object:
    """Typed value of a ``LIMET2_*`` variable, or ``_NON_CAPITO`` (the real loader rejects it)."""
    basso = testo.strip().lower()
    if chiave == "infra.qdrant.managed":
        if basso in _VERO_ENV:
            return True
        return False if basso in _FALSO_ENV else _NON_CAPITO
    if chiave.endswith(".port"):
        try:
            valore = int(testo.strip())
        except ValueError:
            return _NON_CAPITO
        return valore if _porta_valida(valore) else _NON_CAPITO
    if chiave == "infra.ollama.dim":
        try:
            valore = int(testo.strip())
        except ValueError:
            return _NON_CAPITO
        return valore if valore > 0 else _NON_CAPITO
    if chiave == "infra.ollama.model":
        return testo.strip() or _NON_CAPITO
    return testo if _url_valido(testo) else _NON_CAPITO


def nome_variabile(chiave: str) -> str:
    """``infra.qdrant.url`` -> ``LIMET2_INFRA__QDRANT__URL`` (DC-04)."""
    return "LIMET2_" + chiave.upper().replace(".", "__")


def leggi_infra(percorso: Path, ambiente: Mapping[str, str]) -> Infra:
    """Effective settings: ``LIMET2_*`` variable over ``config.yaml`` over the defaults (as ``limet2.config``)."""
    avvisi: list[str] = []
    errori: list[str] = []
    trovati: dict = {}
    try:
        testo = percorso.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        testo = None
    except (OSError, UnicodeDecodeError) as e:
        testo = None
        avvisi.append(f"avviso: {percorso.name} non leggibile ({type(e).__name__}): uso i valori predefiniti")
    if testo is not None:
        trovati, problema = _scorri_yaml(testo)
        if problema:
            avvisi.append(f"avviso: {percorso.name}, {problema}: uso i valori predefiniti")
            trovati = {}

    valori: dict[str, object] = {}
    for chiave in CHIAVI_INFRA:
        if chiave in trovati:
            valore = _da_file(chiave, trovati[chiave])
            if valore is _NON_CAPITO:
                avvisi.append(f"avviso: {percorso.name}, {chiave}: valore non valido o non gestito: uso il predefinito")
            else:
                valori[chiave] = valore
        da_ambiente = ambiente.get(nome_variabile(chiave), "")
        if da_ambiente.strip():
            valore = _da_variabile(chiave, da_ambiente)
            if valore is _NON_CAPITO:
                errori.append(f"{nome_variabile(chiave)} non valida: {da_ambiente!r}")
            else:
                valori[chiave] = valore

    managed = valori.get("infra.qdrant.managed", True)
    port = valori.get("infra.qdrant.port")
    url = valori.get("infra.qdrant.url")
    if managed and url:
        try:
            porta_url = urlparse(str(url)).port
        except ValueError:
            porta_url = None
        if porta_url != (port or PORTA_QDRANT):
            avvisi.append(f"avviso: infra.qdrant.url ({url}) non coincide con la porta di Qdrant: il setup usa la porta")
    return Infra(
        managed=bool(managed),
        port_config=port if isinstance(port, int) else None,
        url_config=str(url) if url else None,
        dashboard_port=int(valori.get("general.dashboard.port", PORTA_DASHBOARD)),
        ollama_url=str(valori.get("infra.ollama.url", OLLAMA_URL)),
        ollama_model=str(valori.get("infra.ollama.model", OLLAMA_MODELLO)),
        ollama_dim=int(valori.get("infra.ollama.dim", OLLAMA_DIM)),
        avvisi=tuple(avvisi),
        errori=tuple(errori),
    )


# --- S1: prerequisites (ST-04) -------------------------------------------------


def chiave_piattaforma(system: str, machine: str) -> str:
    sistema = {"windows": "windows", "linux": "linux"}.get(system.lower(), system.lower())
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "x64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(
        machine.lower(), machine.lower()
    )
    return f"{sistema}-{arch}"


def _versione_uv(testo: str) -> tuple[int, int] | None:
    m = re.search(r"(\d+)\.(\d+)", testo)
    return (int(m.group(1)), int(m.group(2))) if m else None


class Passo:
    id = ""
    titolo = ""
    dipende: tuple[str, ...] = ()
    sempre_applica = False

    def check(self, ctx: Ctx) -> Esito:
        raise NotImplementedError

    def apply(self, ctx: Ctx) -> Esito:
        raise NotImplementedError


class S1Prerequisiti(Passo):
    id = "S1"
    titolo = "Prerequisiti"

    def check(self, ctx: Ctx) -> Esito:
        problemi: list[str] = []
        rimedi: list[str] = []
        avvisi: list[str] = []

        r = ctx.esegui(["uv", "--version"])
        versione = _versione_uv(r.stdout) if r.returncode == 0 else None
        if r.returncode != 0:
            problemi.append("uv non trovato")
            rimedi.append(f"installa uv: {LINK_UV}")
        elif versione is None or versione < UV_MINIMO:
            trovata = r.stdout.strip() or "sconosciuta"
            problemi.append(f"uv ≥ {UV_MINIMO[0]}.{UV_MINIMO[1]} richiesto (trovato: {trovata})")
            rimedi.append("uv self update")

        if ctx.esegui(["git", "--version"]).returncode != 0:
            problemi.append("git non trovato")
            rimedi.append(f"installa git: {LINK_GIT}")

        infra = ctx.infra()
        avvisi.extend(infra.avvisi)
        for errore in infra.errori:
            problemi.append(errore)
            rimedi.append("correggi o rimuovi la variabile d'ambiente")

        if infra.managed:
            problema = self._piattaforma(ctx)
            if problema:
                problemi.append(problema[0])
                rimedi.append(problema[1])
            self._porta_qdrant(ctx, infra, problemi, rimedi)
        elif ctx.opts.qdrant_port:
            avvisi.append("avviso: --qdrant-port ignorata: infra.qdrant.managed è no")

        dashboard = infra.dashboard_port
        if not ctx.port_free(dashboard):
            problemi.append(f"porta {dashboard} occupata")
            rimedi.append(f"libera la porta {dashboard} oppure cambia general.dashboard.port in config.yaml")

        if ctx.esegui(["copilot", "--version"]).returncode != 0:
            avvisi.append("avviso: GitHub Copilot CLI (`copilot`) non trovato nel PATH")

        if problemi:
            return Esito(ERRORE, tuple(problemi), tuple(rimedi), tuple(avvisi))
        return Esito(OK, ("prerequisiti soddisfatti",), (), tuple(avvisi))

    def _porta_qdrant(self, ctx: Ctx, infra: Infra, problemi: list[str], rimedi: list[str]) -> None:
        opzione = ctx.opts.qdrant_port
        if opzione and infra.port_config and opzione != infra.port_config:
            problemi.append(f"--qdrant-port {opzione} diverge da infra.qdrant.port: {infra.port_config}")
            rimedi.append("togli l'opzione oppure cambia infra.qdrant.port in config.yaml (o LIMET2_INFRA__QDRANT__PORT)")
            return
        porta = infra.porta(opzione)
        if porta == infra.dashboard_port:
            problemi.append(f"la porta {porta} è anche quella della dashboard")
            rimedi.append(f"scegli un'altra porta per Qdrant (--qdrant-port N, {PORTA_MIN}-{PORTA_MAX})")
        elif not ctx.port_free(porta) and not self._qdrant_nostro(ctx, porta):
            problemi.append(f"porta {porta} occupata")
            rimedi.append(f"libera la porta oppure scegline un'altra con --qdrant-port N ({PORTA_MIN}-{PORTA_MAX})")

    @staticmethod
    def _piattaforma(ctx: Ctx) -> tuple[str, str] | None:
        chiave = chiave_piattaforma(ctx.system, ctx.machine)
        try:
            lock = json.loads((ctx.plugin_dir / "qdrant.lock").read_text(encoding="utf-8"))
            assets = lock["assets"]
        except (OSError, ValueError, KeyError, TypeError):
            return "qdrant.lock illeggibile", "reinstalla il plugin: il file è parte del plugin"
        if chiave in assets:
            return None
        return (
            f"nessun Qdrant per questa piattaforma ({chiave})",
            "usa un Qdrant esterno: imposta infra.qdrant.managed: no in config.yaml",
        )

    @staticmethod
    def _qdrant_nostro(ctx: Ctx, porta: int) -> bool:
        """True if the port is held by the Qdrant started by the plugin (a re-run is allowed)."""
        try:
            st = qdrant_ctl.status(ctx.paths.qdrant, f"http://127.0.0.1:{porta}", managed=True)
        except qdrant_ctl.QdrantCtlError:
            return False
        return st.state == qdrant_ctl.ATTIVO and st.ready

    def apply(self, ctx: Ctx) -> Esito:
        return self.check(ctx)


# --- S2: folders, lock, log (ST-05) --------------------------------------------


def _leggi_lock(percorso: Path) -> int | None:
    try:
        pid = json.loads(percorso.read_text(encoding="utf-8"))["pid"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return pid if isinstance(pid, int) and not isinstance(pid, bool) else None


def prendi_lock(ctx: Ctx) -> None:
    """Create ``setup.lock`` exclusively. Remove one left by a process that is gone."""
    percorso = ctx.paths.setup_lock
    percorso.parent.mkdir(parents=True, exist_ok=True)
    contenuto = json.dumps({"pid": os.getpid(), "started": datetime.now().astimezone().isoformat(timespec="seconds")})
    for _ in range(2):
        try:
            fd = os.open(percorso, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pid = _leggi_lock(percorso)
            if pid is not None and pid != os.getpid() and ctx.pid_alive(pid):
                raise SetupInCorso(pid) from None
            ctx.log.solo_file(f"setup.lock di un setup non più attivo (pid {pid}) rimosso")
            try:
                percorso.unlink()
            except FileNotFoundError:
                pass
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(contenuto)
        ctx.lock_preso = True
        return
    raise SetupInCorso(_leggi_lock(percorso) or 0)


def rilascia_lock(ctx: Ctx) -> None:
    if ctx.lock_preso and _leggi_lock(ctx.paths.setup_lock) == os.getpid():
        ctx.paths.setup_lock.unlink(missing_ok=True)
    ctx.lock_preso = False


class S2Cartelle(Passo):
    id = "S2"
    titolo = "Cartella dati, blocco e log"
    dipende = ("S1",)
    sempre_applica = True  # the lock must be taken even if the folders exist

    def check(self, ctx: Ctx) -> Esito:
        mancanti = [p.name for p in ctx.paths.directories() if not p.is_dir()]
        if not ctx.paths.home.is_dir():
            return Esito(DA_FARE, (f"la cartella dati {ctx.paths.home} sarà creata",))
        if mancanti:
            return Esito(DA_FARE, (f"cartelle da creare: {', '.join(mancanti)}",))
        return Esito(OK, (f"cartella dati pronta: {ctx.paths.home}",))

    def apply(self, ctx: Ctx) -> Esito:
        prendi_lock(ctx)
        creata = [p.name for p in ctx.paths.directories() if not p.is_dir()]
        home_mod.ensure_dirs(ctx.paths)
        nome = f"setup-{datetime.now():%Y%m%d-%H%M%S}.log"
        ctx.log.collega(ctx.paths.logs / nome)
        messaggi = [f"cartella dati pronta: {ctx.paths.home}", f"log: {ctx.paths.logs / nome}"]
        if creata:
            messaggi.insert(1, f"cartelle create: {', '.join(creata)}")
        return Esito(OK, tuple(messaggi))


# --- S3, S4: Python environment, Graphify and marker (ST-06) -------------------


def _percorso_venv(ctx: Ctx, nome_windows: str, nome_posix: str) -> Path:
    if ctx.system.lower() == "windows":
        return ctx.paths.venv / "Scripts" / nome_windows
    return ctx.paths.venv / "bin" / nome_posix


def python_venv(ctx: Ctx) -> Path:
    return _percorso_venv(ctx, "python.exe", "python")


def graphify_mcp_venv(ctx: Ctx) -> Path:
    return _percorso_venv(ctx, "graphify-mcp.exe", "graphify-mcp")


def impronta_lock(plugin_dir: Path) -> str:
    return hashlib.sha256((plugin_dir / "uv.lock").read_bytes()).hexdigest()


def leggi_marcatore(ctx: Ctx) -> dict | None:
    try:
        dati = json.loads(ctx.paths.venv_marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dati if isinstance(dati, dict) else None


def _coda(testo: str, righe: int = 12) -> tuple[str, ...]:
    return tuple(r for r in testo.strip().splitlines()[-righe:] if r.strip())


class S3Venv(Passo):
    id = "S3"
    titolo = "Ambiente Python (uv sync)"
    dipende = ("S2",)

    def check(self, ctx: Ctx) -> Esito:
        try:
            impronta = impronta_lock(ctx.plugin_dir)
        except OSError as e:
            return Esito(ERRORE, (f"uv.lock non leggibile: {e}",), ("reinstalla il plugin",))
        marcatore = leggi_marcatore(ctx)
        if marcatore is None or not python_venv(ctx).is_file():
            return Esito(DA_FARE, ("l'ambiente Python sarà creato con uv sync",))
        if marcatore.get("uv_lock_sha256") != impronta:
            return Esito(DA_FARE, ("uv.lock è cambiato: l'ambiente Python sarà aggiornato",))
        return Esito(OK, ("ambiente Python aggiornato",))

    def apply(self, ctx: Ctx) -> Esito:
        cmd = [
            "uv", "sync", "--project", str(ctx.plugin_dir), "--frozen", "--no-dev",
            "--no-install-project", "--managed-python", "--python", PYTHON_VERSIONE,
        ]  # fmt: skip
        r = ctx.esegui(cmd, {"UV_PROJECT_ENVIRONMENT": str(ctx.paths.venv)}, timeout=TIMEOUT_SYNC)
        if r.returncode != 0:
            return Esito(
                ERRORE,
                ("uv sync non è riuscito:", *_coda(r.stderr or r.stdout)),
                (
                    "controlla la connessione di rete e il proxy (HTTPS_PROXY), poi rilancia il setup",
                    "se l'ambiente è rimasto a metà: setup.py --repair",
                ),
            )
        return Esito(OK, ("ambiente Python creato",))


class S4Graphify(Passo):
    id = "S4"
    titolo = "Graphify e marcatore dell'ambiente"
    dipende = ("S3",)

    def check(self, ctx: Ctx) -> Esito:
        python = python_venv(ctx)
        if not python.is_file():
            return Esito(DA_FARE, ("si verifica dopo la creazione dell'ambiente Python",))
        # Always the venv interpreter and script: never the graphify found on the PATH (BUG-36).
        r = ctx.esegui([str(python), "-c", "import importlib.metadata as m; print(m.version('graphifyy'))"])
        versione = r.stdout.strip()
        if r.returncode != 0 or versione != GRAPHIFY_VERSIONE:
            trovata = versione if r.returncode == 0 and versione else "assente"
            return Esito(
                ERRORE,
                (f"graphifyy {GRAPHIFY_VERSIONE} richiesto, trovato: {trovata}",),
                ("setup.py --repair",),
            )
        if not graphify_mcp_venv(ctx).is_file():
            return Esito(
                ERRORE,
                (f"graphify-mcp non trovato: {graphify_mcp_venv(ctx)}",),
                ("setup.py --repair",),
            )
        r = ctx.esegui([str(python), "-c", "import platform; print(platform.python_version())"])
        versione_python = r.stdout.strip()
        if r.returncode != 0 or not versione_python:
            return Esito(ERRORE, ("versione di Python del venv non leggibile",), ("setup.py --repair",))
        try:
            versione_plugin = json.loads((ctx.plugin_dir / "plugin.json").read_text(encoding="utf-8"))["version"]
            atteso = {
                "uv_lock_sha256": impronta_lock(ctx.plugin_dir),
                "plugin_version": versione_plugin,
                "python": versione_python,
                "graphify": versione,
            }
        except (OSError, ValueError, KeyError) as e:
            return Esito(ERRORE, (f"plugin.json o uv.lock non leggibili: {e}",), ("reinstalla il plugin",))
        self._atteso = atteso
        messaggi = (f"Graphify {versione}, Python {versione_python}",)
        if leggi_marcatore(ctx) == atteso:
            return Esito(OK, messaggi)
        return Esito(DA_FARE, (*messaggi, "il marcatore sarà scritto"))

    def apply(self, ctx: Ctx) -> Esito:
        fsutil.atomic_write_text(ctx.paths.venv_marker, json.dumps(self._atteso, indent=2) + "\n")
        return Esito(OK, (f"marcatore scritto: {ctx.paths.venv_marker}",))


# --- S5: native Qdrant (ST-07) -------------------------------------------------


@dataclass(frozen=True)
class AssetQdrant:
    versione: str
    nome: str
    sha256: str
    binario: str  # file name of the executable inside the archive


def asset_qdrant(ctx: Ctx) -> AssetQdrant:
    """The release asset of ``qdrant.lock`` for this platform. Raises ValueError if it cannot be found."""
    chiave = chiave_piattaforma(ctx.system, ctx.machine)
    try:
        lock = json.loads((ctx.plugin_dir / "qdrant.lock").read_text(encoding="utf-8"))
        asset = lock["assets"][chiave]
        versione, nome, impronta = str(lock["version"]), asset["name"], asset["sha256"].lower()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ValueError(f"qdrant.lock illeggibile o senza asset per {chiave}") from None
    if not re.fullmatch(r"[0-9A-Za-z.+_-]+", versione) or Path(nome).name != nome or not nome:
        raise ValueError("qdrant.lock: versione o nome dell'asset non validi")
    return AssetQdrant(versione, nome, impronta, "qdrant.exe" if chiave.startswith("windows") else "qdrant")


def testo_config_qdrant(paths: home_mod.HomePaths, porta: int) -> str:
    """``qdrant/config.yaml``: local only, no telemetry, no API key (DEC-45), data under ``qdrant/``."""

    def stringa(valore: Path) -> str:
        return json.dumps(str(valore), ensure_ascii=False)  # a JSON string is a valid YAML double-quoted scalar

    return (
        "# Generated by the LIMET2-Copilot setup. Do not edit: the setup rewrites it.\n"
        "service:\n"
        "  host: 127.0.0.1\n"
        f"  http_port: {porta}\n"
        "  grpc_port: null\n"
        "  enable_cors: false\n"
        "storage:\n"
        f"  storage_path: {stringa(paths.qdrant_storage)}\n"
        f"  snapshots_path: {stringa(paths.qdrant_snapshots)}\n"
        "telemetry_disabled: true\n"
    )


def _sha256_file(percorso: Path) -> str:
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _controlla_nome(nome: str) -> None:
    """Reject absolute paths, drive letters and ``..`` in an archive entry [DEDOTTO: path traversal]."""
    normale = nome.replace("\\", "/")
    if (
        PurePosixPath(normale).is_absolute()
        or PureWindowsPath(nome).is_absolute()
        or PureWindowsPath(nome).drive
        or ".." in normale.split("/")
    ):
        raise ValueError(f"percorso non ammesso nell'archivio: {nome}")


def _estrai(archivio: Path, destinazione: Path, nome_asset: str) -> None:
    destinazione.mkdir(parents=True)
    if nome_asset.endswith(".zip"):
        with zipfile.ZipFile(archivio) as z:
            for voce in z.infolist():
                _controlla_nome(voce.filename)
            z.extractall(destinazione)
        return
    with tarfile.open(archivio, "r:*") as t:
        membri = t.getmembers()
        for membro in membri:
            _controlla_nome(membro.name)
            if not (membro.isfile() or membro.isdir()):
                raise ValueError(f"voce non ammessa nell'archivio: {membro.name}")
        t.extractall(destinazione, members=membri, filter="data")


RIMEDI_DOWNLOAD = (
    "controlla la rete e il proxy (HTTPS_PROXY); un antivirus può bloccare il download o il file",
    "oppure usa un Qdrant esterno: infra.qdrant.managed: no e infra.qdrant.url in config.yaml",
)


@dataclass(frozen=True)
class _Piano:
    asset: AssetQdrant
    porta: int
    url: str
    binario: Path
    config: str
    scarica: bool
    scrivi_config: bool
    riavvia: bool
    azioni: tuple[str, ...]


class S5Qdrant(Passo):
    id = "S5"
    titolo = "Qdrant (database vettoriale locale)"
    dipende = ("S2",)

    def check(self, ctx: Ctx) -> Esito:
        infra = ctx.infra()
        if not infra.managed:
            return self._esterno(ctx, infra)
        piano = self._piano(ctx, infra)
        if isinstance(piano, Esito):
            return piano
        if not piano.azioni:
            return Esito(OK, (f"Qdrant {piano.asset.versione} attivo su {piano.url}",))
        return Esito(DA_FARE, piano.azioni)

    def apply(self, ctx: Ctx) -> Esito:
        infra = ctx.infra()
        if not infra.managed:
            return self._esterno(ctx, infra)
        piano = self._piano(ctx, infra)
        if isinstance(piano, Esito):
            return piano
        messaggi: list[str] = []
        qdir = ctx.paths.qdrant
        if piano.scarica:
            errore = self._installa(ctx, piano.asset, piano.binario)
            if errore:
                return errore
            messaggi.append(f"Qdrant {piano.asset.versione} installato in {piano.binario.parent}")
        try:
            if piano.riavvia:
                qdrant_ctl.stop(qdir)
            if piano.scrivi_config:
                fsutil.atomic_write_text(ctx.paths.qdrant_config, piano.config)
                messaggi.append(f"configurazione scritta: {ctx.paths.qdrant_config}")
            stato = qdrant_ctl.start(qdir, piano.binario, ctx.paths.qdrant_config, piano.url)
        except (qdrant_ctl.QdrantCtlError, OSError) as e:
            return Esito(
                ERRORE,
                tuple(str(e).splitlines()) or (type(e).__name__,),
                (f"guarda il log: {ctx.paths.logs / 'qdrant.log'}", "poi rilancia il setup"),
            )
        messaggi.append(f"Qdrant attivo su {piano.url} (pid {stato.pid})")
        return Esito(OK, tuple(messaggi))

    @staticmethod
    def _esterno(ctx: Ctx, infra: Infra) -> Esito:
        url = infra.url(None)
        stato = qdrant_ctl.status(ctx.paths.qdrant, url, managed=False)
        if stato.state == qdrant_ctl.ATTIVO:
            return Esito(OK, (f"Qdrant esterno raggiungibile: {url}",))
        return Esito(
            ERRORE,
            (f"Qdrant esterno non raggiungibile: {url}",),
            ("avvia il servizio, oppure correggi infra.qdrant.url in config.yaml",),
        )

    @staticmethod
    def _piano(ctx: Ctx, infra: Infra) -> "_Piano | Esito":
        try:
            asset = asset_qdrant(ctx)
        except ValueError as e:
            return Esito(ERRORE, (str(e),), ("reinstalla il plugin, oppure usa infra.qdrant.managed: no",))
        porta = infra.porta(ctx.opts.qdrant_port)
        url = infra.url(ctx.opts.qdrant_port)
        try:
            stato = qdrant_ctl.status(ctx.paths.qdrant, url, managed=True)
        except qdrant_ctl.QdrantCtlError as e:
            return Esito(ERRORE, (str(e),))
        if stato.state == qdrant_ctl.ESTRANEO:
            return Esito(
                ERRORE,
                (f"porta {porta} occupata da un processo estraneo",),
                (f"libera la porta oppure scegline un'altra con --qdrant-port N ({PORTA_MIN}-{PORTA_MAX})",),
            )
        binario = ctx.paths.qdrant_version_dir(asset.versione) / asset.binario
        config = testo_config_qdrant(ctx.paths, porta)
        try:
            config_attuale = ctx.paths.qdrant_config.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            config_attuale = None
        scarica = not binario.is_file()
        scrivi_config = config_attuale != config
        attivo = stato.state == qdrant_ctl.ATTIVO
        versione_diversa = attivo and stato.ready and stato.version is not None and stato.version != asset.versione
        riavvia = attivo and (scarica or scrivi_config or versione_diversa)
        azioni: list[str] = []
        if scarica:
            azioni.append(f"Qdrant {asset.versione} sarà scaricato ({asset.nome}) e verificato con SHA-256")
        if scrivi_config:
            azioni.append("la configurazione di Qdrant sarà scritta")
        if riavvia:
            azioni.append("Qdrant sarà riavviato")
        elif not attivo:
            azioni.append(f"Qdrant sarà avviato su {url}")
        elif not stato.ready:
            azioni.append("Qdrant non risponde ancora a /readyz: si attende")
        return _Piano(asset, porta, url, binario, config, scarica, scrivi_config, riavvia, tuple(azioni))

    @staticmethod
    def _installa(ctx: Ctx, asset: AssetQdrant, binario: Path) -> Esito | None:
        """Download, verify, extract. Returns an ERRORE ``Esito``, or None on success. Nothing is left behind on failure."""
        qdir = ctx.paths.qdrant
        qdir.mkdir(parents=True, exist_ok=True)
        for residuo in qdir.iterdir():  # leftovers of an interrupted run (never ``storage`` or ``snapshots``)
            if residuo.is_file() and residuo.name.endswith(".part"):
                residuo.unlink(missing_ok=True)
            elif residuo.is_dir() and ".tmp-" in residuo.name:
                shutil.rmtree(residuo, ignore_errors=True)
        pid = os.getpid()
        temporaneo = qdir / f"{asset.nome}.{pid}.part"
        estratto = qdir / f"{asset.versione}.tmp-{pid}"
        finale = binario.parent
        url = f"{QDRANT_REPO_URL}/v{asset.versione}/{asset.nome}"
        cmd = [
            "curl", "-fL", "--proto", "=https", "--proto-redir", "=https", "--silent", "--show-error",
            "--connect-timeout", "30", "--max-time", str(TIMEOUT_DOWNLOAD), "-o", str(temporaneo), url,
        ]  # fmt: skip
        try:
            r = ctx.esegui(cmd, timeout=TIMEOUT_DOWNLOAD + 60)
            if r.returncode == 127:
                return Esito(
                    ERRORE,
                    ("curl non trovato: serve per scaricare Qdrant",),
                    (
                        "installa curl (Windows 10 e successivi lo includono) e mettilo nel PATH",
                        "oppure usa un Qdrant esterno: infra.qdrant.managed: no in config.yaml",
                    ),
                )
            if r.returncode != 0:
                return Esito(
                    ERRORE,
                    (f"download di Qdrant non riuscito (curl, codice {r.returncode}):", *_coda(r.stderr or r.stdout, 4)),
                    RIMEDI_DOWNLOAD,
                )
            if not temporaneo.is_file():
                return Esito(ERRORE, ("curl non ha prodotto il file scaricato",), RIMEDI_DOWNLOAD)
            ottenuto = _sha256_file(temporaneo)
            if ottenuto != asset.sha256:
                return Esito(
                    ERRORE,
                    (
                        "hash non valido: il file scaricato non è quello atteso, non è stato estratto nulla",
                        f"atteso   {asset.sha256}",
                        f"ottenuto {ottenuto}",
                    ),
                    ("riprova; se si ripete, la rete o un antivirus altera il file", RIMEDI_DOWNLOAD[1]),
                )
            try:
                _estrai(temporaneo, estratto, asset.nome)
                if not (estratto / asset.binario).is_file():
                    raise ValueError(f"l'archivio non contiene {asset.binario}")
                if os.name != "nt":
                    (estratto / asset.binario).chmod(0o755)
                if finale.exists():  # a previous, incomplete installation (the binary was missing)
                    shutil.rmtree(finale)
                os.replace(estratto, finale)
            except (ValueError, OSError, zipfile.BadZipFile, tarfile.TarError) as e:
                return Esito(
                    ERRORE,
                    (f"estrazione di Qdrant non riuscita: {type(e).__name__}: {e}",),
                    ("riprova; se si ripete, il file scaricato è danneggiato o un antivirus lo ha bloccato",),
                )
            return None
        finally:
            temporaneo.unlink(missing_ok=True)
            shutil.rmtree(estratto, ignore_errors=True)


# --- S6: shared Ollama (ST-08) -------------------------------------------------


def _url_ollama(url: str) -> str:
    """Ollama is always contacted on 127.0.0.1 even if the user wrote ``localhost`` (OPT-50)."""
    analizzato = urlparse(url)
    if analizzato.hostname == "localhost":
        porta = f":{analizzato.port}" if analizzato.port else ""
        analizzato = analizzato._replace(netloc=f"127.0.0.1{porta}")
    return analizzato.geturl().rstrip("/")


def _versione_ollama(testo: str) -> tuple[int, int, int] | None:
    m = re.match(r"\s*v?(\d+)\.(\d+)\.(\d+)", testo)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _nome_completo(modello: str) -> str:
    return modello if ":" in modello else f"{modello}:latest"


def _json_o_nulla(corpo: bytes) -> dict | None:
    try:
        dati = json.loads(corpo)
    except ValueError:
        return None
    return dati if isinstance(dati, dict) else None


class _Avanzamento:
    """Turns the events of ``/api/pull`` into a few log lines (one per phase, then every 10 %)."""

    def __init__(self, log: Log):
        self._log = log
        self._ultimo: dict[str, int] = {}

    def __call__(self, evento: dict) -> None:
        stato = str(evento.get("status", ""))
        totale, fatto = evento.get("total"), evento.get("completed")
        if isinstance(totale, int) and isinstance(fatto, int) and totale > 0:
            percento = fatto * 100 // totale
            if percento // 10 > self._ultimo.get(stato, -1):
                self._ultimo[stato] = percento // 10
                self._log.scrivi(f"        {stato}: {percento}% ({fatto // 1_000_000} di {totale // 1_000_000} MB)")
        elif stato not in self._ultimo:
            self._ultimo[stato] = 0
            self._log.scrivi(f"        {stato}")


class S6Ollama(Passo):
    id = "S6"
    titolo = "Ollama (modello di embedding)"
    dipende = ("S2",)

    def check(self, ctx: Ctx) -> Esito:
        return self._verifica(ctx, agisci=False)

    def apply(self, ctx: Ctx) -> Esito:
        return self._verifica(ctx, agisci=True)

    def _verifica(self, ctx: Ctx, agisci: bool) -> Esito:
        infra = ctx.infra()
        url, modello = _url_ollama(infra.ollama_url), infra.ollama_model
        messaggi: list[str] = []
        modelli = self._modelli(ctx, url)
        if isinstance(modelli, Esito):
            return modelli
        if modelli is None:
            esito = self._assente(ctx, url, agisci)
            if esito is not None:
                return esito
            modelli = self._modelli(ctx, url)
            if not isinstance(modelli, tuple):
                return modelli or Esito(ERRORE, (f"Ollama non risponde su {url}",), ("avvialo e rilancia il setup",))
            messaggi.append("Ollama installato")
        errore = self._controlla_versione(ctx, url)
        if isinstance(errore, Esito):
            return errore
        versione = errore
        messaggi.append(f"Ollama {versione} su {url}")
        if _nome_completo(modello) not in modelli:
            if not agisci:
                return Esito(DA_FARE, (*messaggi, f"il modello {modello} sarà scaricato con /api/pull"))
            rimedi_download = (
                "scarica il modello solo dopo averne letto dimensione e conseguenze",
                "rilancia il setup in un terminale, oppure usa --confirm-model-download",
            )
            if not ctx.opts.confirm_model_download:
                if not ctx.interattivo():
                    return Esito(
                        ERRORE,
                        (*messaggi, f"download del modello {modello} non confermato"),
                        rimedi_download,
                    )
                try:
                    risposta = ctx.chiedi(
                        f"        Scaricare il modello {modello} da Ollama? [s/N] "
                    )
                except (EOFError, KeyboardInterrupt):
                    risposta = ""
                if risposta.strip().lower() not in ("s", "si", "sì", "y", "yes"):
                    return Esito(
                        ERRORE,
                        (*messaggi, f"download del modello {modello} non confermato"),
                        rimedi_download,
                    )
            ctx.log.scrivi(f"        scarico il modello {modello} (può richiedere alcuni minuti)")
            errore_pull = ctx.scarica(url, modello, _Avanzamento(ctx.log))
            if errore_pull:
                return Esito(
                    ERRORE,
                    (*messaggi, f"download del modello {modello} non riuscito: {errore_pull}"),
                    ("controlla la rete e lo spazio su disco, poi rilancia il setup: il download riparte",),
                )
            messaggi.append(f"modello {modello} scaricato")
        else:
            messaggi.append(f"modello {modello} presente")
        errore_embed = self._prova_embedding(ctx, url, modello, infra.ollama_dim)
        if errore_embed:
            return errore_embed
        messaggi.append(f"embedding di prova: {infra.ollama_dim} dimensioni")
        return Esito(OK, tuple(messaggi))

    @staticmethod
    def _modelli(ctx: Ctx, url: str) -> "tuple[str, ...] | Esito | None":
        """Names of the installed models; None if nothing answers; an Esito if the answer is not Ollama's."""
        r = ctx.http("GET", f"{url}/api/tags", None)
        if r is None:
            return None
        dati = _json_o_nulla(r[1]) if r[0] == 200 else None
        if dati is None or not isinstance(dati.get("models", []), list):
            return Esito(
                ERRORE,
                (f"{url}/api/tags ha risposto HTTP {r[0]} senza un elenco di modelli: non sembra Ollama",),
                ("controlla infra.ollama.url in config.yaml",),
            )
        return tuple(str(m.get("name", "")) for m in dati.get("models", []) if isinstance(m, dict))

    @staticmethod
    def _controlla_versione(ctx: Ctx, url: str) -> "str | Esito":
        r = ctx.http("GET", f"{url}/api/version", None)
        dati = _json_o_nulla(r[1]) if r and r[0] == 200 else None
        testo = str(dati.get("version", "")) if dati else ""
        versione = _versione_ollama(testo)
        minima = ".".join(map(str, OLLAMA_VERSIONE_MINIMA))
        if versione is None:
            return Esito(
                ERRORE,
                (f"la versione di Ollama non è leggibile da {url}/api/version",),
                (f"serve Ollama {minima} o successivo: aggiornalo da {LINK_OLLAMA}",),
            )
        if versione < OLLAMA_VERSIONE_MINIMA:
            return Esito(
                ERRORE,
                (f"Ollama ≥ {minima} richiesto, trovato {testo}",),
                (
                    f"aggiorna Ollama da {LINK_OLLAMA} e rilancia il setup",
                    "il setup non aggiorna Ollama da solo: è condiviso con altri strumenti",
                ),
            )
        return testo

    @staticmethod
    def _prova_embedding(ctx: Ctx, url: str, modello: str, dim: int) -> Esito | None:
        corpo = json.dumps({"model": modello, "input": "prova"}).encode("utf-8")
        r = ctx.http("POST", f"{url}/api/embed", corpo, timeout=TIMEOUT_EMBED)
        if r is None:
            return Esito(ERRORE, (f"Ollama non risponde all'embedding di prova ({url}/api/embed)",), ("rilancia il setup",))
        dati = _json_o_nulla(r[1])
        if r[0] != 200 or dati is None:
            dettaglio = str(dati.get("error", "")) if dati else ""
            return Esito(
                ERRORE,
                (f"embedding di prova non riuscito con {modello}: HTTP {r[0]} {dettaglio}".strip(),),
                (f"controlla che {modello} sia un modello di embedding, o cambia infra.ollama.model",),
            )
        vettori = dati.get("embeddings")
        if not (isinstance(vettori, list) and vettori and isinstance(vettori[0], list)):
            return Esito(ERRORE, ("la risposta di /api/embed non contiene embeddings",), ("rilancia il setup",))
        trovata = len(vettori[0])
        if trovata != dim:
            return Esito(
                ERRORE,
                (f"{modello} produce vettori di {trovata} dimensioni, ma infra.ollama.dim è {dim}",),
                (
                    f"correggi infra.ollama.dim in config.yaml (valore: {trovata}), o scegli un altro modello",
                    "se cambi modello o dimensione serve un Re-index con --force",
                ),
            )
        return None

    def _assente(self, ctx: Ctx, url: str, agisci: bool) -> Esito | None:
        """Ollama does not answer. Returns the outcome to stop with, or None if it was installed and now answers."""
        host = urlparse(url).hostname
        if host not in HOST_LOCALI:
            return Esito(
                ERRORE,
                (f"Ollama non risponde su {url}",),
                ("avvia il servizio, oppure correggi infra.ollama.url in config.yaml",),
            )
        if ctx.trova("ollama"):
            return Esito(
                ERRORE,
                (f"Ollama è installato ma non risponde su {url}",),
                ("avvialo (applicazione Ollama, oppure `ollama serve`) e rilancia il setup",),
            )
        sistema = chiave_piattaforma(ctx.system, ctx.machine).split("-")[0]
        comando = COMANDI_OLLAMA.get(sistema)
        if comando is None:
            return Esito(
                ERRORE,
                ("Ollama non è installato",),
                (f"installalo da {LINK_OLLAMA} e rilancia il setup",),
            )
        testo, argv = comando
        rimedi = (f"installa Ollama con il comando ufficiale: {testo}", "poi rilancia il setup")
        if not agisci:
            return Esito(DA_FARE, ("Ollama non è installato", f"comando ufficiale: {testo}"))
        if not ctx.interattivo():
            return Esito(
                ERRORE,
                ("Ollama non è installato", "il setup lo installa solo dopo una conferma interattiva (--yes non basta)"),
                rimedi,
            )
        ctx.log.scrivi("        Ollama non è installato. Comando ufficiale:")
        ctx.log.scrivi(f"          {testo}")
        try:
            risposta = ctx.chiedi("        Eseguirlo ora? [s/N] ")
        except (EOFError, KeyboardInterrupt):
            risposta = ""
        if risposta.strip().lower() not in ("s", "si", "sì", "y", "yes"):
            return Esito(ERRORE, ("installazione di Ollama non confermata",), rimedi)
        codice = ctx.installa(argv)
        ctx.log.solo_file(f"$ {testo} -> {codice}")
        if codice != 0:
            return Esito(ERRORE, (f"l'installazione di Ollama è terminata con codice {codice}",), rimedi)
        trascorso = 0.0
        while trascorso < ATTESA_OLLAMA:
            if ctx.http("GET", f"{url}/api/tags", None) is not None:
                return None
            ctx.attendi(3.0)
            trascorso += 3.0
        return Esito(
            ERRORE,
            (f"Ollama è stato installato ma non risponde su {url}",),
            ("avvialo (applicazione Ollama, oppure `ollama serve`) e rilancia il setup",),
        )


# --- S7: configuration and registry (ST-09) ------------------------------------

_CODICE_CONFIG = "import sys; sys.path.insert(0, sys.argv[1]); from limet2.config import main; sys.exit(main(sys.argv[2:]))"


class S7Configurazione(Passo):
    id = "S7"
    titolo = "Configurazione e registry dei progetti"
    dipende = ("S2", "S3")

    @staticmethod
    def _config(ctx: Ctx, *argomenti: str) -> Risultato:
        """Run ``limet2.config`` with the venv interpreter: the schema stays in one place (DC-07)."""
        cmd = [str(python_venv(ctx)), "-c", _CODICE_CONFIG, str(ctx.plugin_dir / "lib"), *argomenti]
        return ctx.esegui(cmd)

    @staticmethod
    def _malformata(r: Risultato) -> Esito:
        causa = (r.stderr or r.stdout).strip().removeprefix("errore:").strip() or f"codice {r.returncode}"
        causa = re.sub(r"(\w+\.yaml):(\d+)", r"\1 riga \2", causa)
        return Esito(
            ERRORE,
            ("config.yaml non è valido, il file non è stato toccato:", *causa.splitlines()),
            ("correggi config.yaml alla riga indicata e rilancia il setup",),
        )

    def check(self, ctx: Ctx) -> Esito:
        da_fare: list[str] = []
        if ctx.paths.config.exists():
            if python_venv(ctx).is_file():  # write-defaults only reads an existing file
                r = self._config(ctx, "write-defaults", "--home", str(ctx.paths.home))
                if r.returncode != 0:
                    return self._malformata(r)
        else:
            da_fare.append("config.yaml sarà scritto con i valori predefiniti")
        if not ctx.paths.projects.exists():
            da_fare.append("projects.json sarà creato vuoto")
        if da_fare:
            return Esito(DA_FARE, tuple(da_fare))
        return Esito(OK, ("config.yaml e projects.json presenti",))

    def apply(self, ctx: Ctx) -> Esito:
        argomenti = ["write-defaults", "--home", str(ctx.paths.home)]
        if ctx.opts.qdrant_port:
            argomenti += ["--qdrant-port", str(ctx.opts.qdrant_port)]
        esisteva = ctx.paths.config.exists()
        r = self._config(ctx, *argomenti)
        if r.returncode != 0:
            return self._malformata(r)
        messaggi = ["config.yaml già presente: non modificato" if esisteva else "config.yaml scritto con i valori predefiniti"]
        avvisi: list[str] = []
        porta = ctx.opts.qdrant_port
        if esisteva and porta and porta != (ctx.infra().port_config or PORTA_QDRANT):
            avvisi.append(
                f"avviso: Qdrant usa la porta {porta}, ma config.yaml ha un'altra porta: "
                "il resto del plugin legge config.yaml, quindi allineala"
            )
        if not ctx.paths.projects.exists():
            fsutil.atomic_write_text(ctx.paths.projects, "{}\n")
            messaggi.append("projects.json creato vuoto")
        return Esito(OK, tuple(messaggi), avvisi=tuple(avvisi))


# --- S8: summary (ST-10) -------------------------------------------------------

_CODICE_DOCTOR = "import sys; sys.path.insert(0, sys.argv[1]); from limet2.doctor import main; sys.exit(main(sys.argv[2:]))"
TIMEOUT_DOCTOR = 180.0  # seconds: the doctor probes Qdrant, Ollama and a search


class S8Riepilogo(Passo):
    id = "S8"
    titolo = "Riepilogo"

    @staticmethod
    def _doctor(ctx: Ctx) -> tuple[list[str], int]:
        """Run the full doctor with the venv interpreter. Returns the report lines and its error count."""
        python = python_venv(ctx)
        if not python.is_file():
            return ["Doctor: non eseguito, l'ambiente Python del plugin non c'è ancora"], 0
        cmd = [str(python), "-c", _CODICE_DOCTOR, str(ctx.plugin_dir / "lib"), "--json"]
        r = ctx.esegui(cmd, timeout=TIMEOUT_DOCTOR)
        try:
            rapporto = json.loads(r.stdout)
            sommario = rapporto["summary"]
            controlli = rapporto["checks"]
        except (ValueError, KeyError, TypeError):
            causa = (r.stderr or r.stdout).strip().splitlines()[-1:] or [f"codice {r.returncode}"]
            return [f"Doctor: non riuscito a produrre il rapporto ({causa[0]})"], 0
        righe = [
            f"Doctor: {sommario['ok']} ok, {sommario['warn']} avvisi, {sommario['error']} errori, {sommario['info']} info"
        ]
        etichette = {"error": "ERRORE", "warn": "AVVISO"}
        for c in controlli:
            if c["status"] not in etichette:
                continue
            righe.append(f"    doctor {etichette[c['status']]} {c['title']}: {c['cause']}")
            if c.get("remedy"):
                righe.append(f"        rimedio: {c['remedy']}")
            if c.get("command"):
                righe.append(f"        comando: {c['command']}")
        return righe, int(sommario["error"])

    def check(self, ctx: Ctx) -> Esito:
        righe: list[str] = []
        errori = da_fare = 0
        for id_passo, (titolo, esito) in ctx.esiti.items():
            righe.append(f"{id_passo} {esito.stato:<8} {titolo}")
            if esito.stato != OK:
                for causa in esito.messaggi[:3]:
                    righe.append(f"    causa: {causa}")
                for rimedio in esito.rimedi:
                    righe.append(f"    rimedio: {rimedio}")
            errori += esito.stato in (ERRORE, SALTATO)
            da_fare += esito.stato == DA_FARE
        righe_doctor, errori_doctor = self._doctor(ctx)
        righe.extend(righe_doctor)  # a doctor error is reported but never undoes a setup that succeeded
        if errori:
            righe.append("Prossimo passo: applica i rimedi indicati e rilancia il setup.")
        elif da_fare:
            righe.append("Prossimo passo: rilancia il setup senza --check per applicare le azioni.")
        elif errori_doctor:
            righe.append("Prossimo passo: applica i rimedi indicati dal doctor.")
        else:
            righe.append("Prossimo passo: nessuno.")
        return Esito(OK, tuple(righe))


# --- Removal helpers, S9 (--sync) and R1, R2 (--repair) (ST-11) ----------------

TIMEOUT_SNAPSHOT = 900.0  # seconds, one snapshot of a collection
_NOME_VERSIONE = re.compile(r"\d+(?:\.\d+)+(?:[-+][0-9A-Za-z.+_-]+)?")


def _e_collegamento(percorso: Path) -> bool:
    return percorso.is_symlink() or os.path.isjunction(percorso)


def rimuovi(percorso: Path) -> str | None:
    """Remove a file, a link or a folder tree. A link is removed, never followed. Returns the error, or None."""

    def gestore(funzione, voce, errore):
        if not isinstance(errore, PermissionError):
            raise errore
        os.chmod(voce, stat.S_IWRITE)  # read-only entry (Windows)
        funzione(voce)

    try:
        if _e_collegamento(percorso):
            if os.name == "nt" and percorso.is_dir():
                os.rmdir(percorso)
            else:
                percorso.unlink()
        elif percorso.is_dir():
            shutil.rmtree(percorso, onexc=gestore)
        else:
            try:
                percorso.unlink()
            except PermissionError:
                os.chmod(percorso, stat.S_IWRITE)
                percorso.unlink()
    except FileNotFoundError:
        return None
    except OSError as e:
        return f"{percorso}: {e}"
    return None


def versioni_qdrant(ctx: Ctx) -> list[Path]:
    """The ``qdrant/<version>/`` folders (never storage, snapshots or leftovers of an interrupted install)."""
    try:
        voci = sorted(ctx.paths.qdrant.iterdir())
    except OSError:
        return []
    return [v for v in voci if _NOME_VERSIONE.fullmatch(v.name) and v.is_dir() and not _e_collegamento(v)]


def residui_qdrant(ctx: Ctx) -> list[Path]:
    try:
        voci = sorted(ctx.paths.qdrant.iterdir())
    except OSError:
        return []
    return [v for v in voci if (v.is_file() and v.name.endswith(".part")) or (v.is_dir() and ".tmp-" in v.name)]


@dataclass(frozen=True)
class _PianoSync:
    tipo: str  # "pulizia" or "aggiorna"
    asset: AssetQdrant
    url: str
    porta: int
    nuovo: Path  # binary of the version pinned by qdrant.lock
    vecchie: tuple[Path, ...]  # folders of other versions
    in_esecuzione: bool
    versione_attiva: str | None
    vecchio_bin: Path | None  # binary of the running version, to restart it on failure
    azioni: tuple[str, ...]


class S9Qdrant(Passo):
    id = "S9"
    titolo = "Aggiornamento di Qdrant"
    dipende = ("S4",)

    def check(self, ctx: Ctx) -> Esito:
        piano = self._piano(ctx)
        return piano if isinstance(piano, Esito) else Esito(DA_FARE, piano.azioni)

    def apply(self, ctx: Ctx) -> Esito:
        piano = self._piano(ctx)
        if isinstance(piano, Esito):
            return piano
        if piano.tipo == "pulizia":
            return self._concludi(ctx, piano, [f"Qdrant {piano.asset.versione} già attivo su {piano.url}"])
        return self._aggiorna(ctx, piano)

    @staticmethod
    def _piano(ctx: Ctx) -> "_PianoSync | Esito":
        infra = ctx.infra()
        if not infra.managed:
            return Esito(OK, ("Qdrant esterno: nulla da aggiornare",))
        try:
            asset = asset_qdrant(ctx)
        except ValueError as e:
            return Esito(ERRORE, (str(e),), ("reinstalla il plugin, oppure usa infra.qdrant.managed: no",))
        porta = infra.porta(ctx.opts.qdrant_port)
        url = infra.url(ctx.opts.qdrant_port)
        try:
            stato = qdrant_ctl.status(ctx.paths.qdrant, url, managed=True)
        except qdrant_ctl.QdrantCtlError as e:
            return Esito(ERRORE, (str(e),))
        if stato.state == qdrant_ctl.ESTRANEO:
            return Esito(
                ERRORE,
                (f"porta {porta} occupata da un processo estraneo",),
                (f"libera la porta oppure scegline un'altra con --qdrant-port N ({PORTA_MIN}-{PORTA_MAX})",),
            )
        attivo = stato.state == qdrant_ctl.ATTIVO
        if attivo and (not stato.ready or stato.version is None):
            return Esito(
                ERRORE,
                ("Qdrant è attivo ma non risponde a /readyz o la sua versione non è leggibile: non lo aggiorno",),
                (f"guarda il log: {ctx.paths.logs / 'qdrant.log'}", "ferma Qdrant (setup.py --uninstall) e rilancia il setup"),
            )
        nuovo = ctx.paths.qdrant_version_dir(asset.versione) / asset.binario
        vecchie = tuple(v for v in versioni_qdrant(ctx) if v.name != asset.versione)
        if attivo and stato.version == asset.versione:
            if not vecchie:
                return Esito(OK, (f"Qdrant {asset.versione} attivo su {url}: nulla da fare",))
            nomi = ", ".join(v.name for v in vecchie)
            return _PianoSync("pulizia", asset, url, porta, nuovo, vecchie, True, stato.version, None,
                              (f"versioni vecchie da rimuovere: {nomi}",))  # fmt: skip
        if not attivo and not vecchie:
            if nuovo.is_file():
                return Esito(OK, (f"Qdrant {asset.versione} installato ma fermo: avvialo con il setup senza --sync",))
            return Esito(ERRORE, ("Qdrant non è installato",), ("esegui il setup senza --sync",))
        vecchio_bin = None
        if attivo:
            vecchio_bin = ctx.paths.qdrant_version_dir(stato.version) / asset.binario
            if not vecchio_bin.is_file():
                return Esito(
                    ERRORE,
                    (f"Qdrant {stato.version} è attivo ma il suo binario manca: non potrei ripristinarlo",),
                    ("ferma Qdrant (setup.py --uninstall) e rilancia il setup senza --sync",),
                )
        da = f"Qdrant {stato.version}" if attivo else "la versione installata"
        azioni = [f"{da} sarà aggiornato a Qdrant {asset.versione}"]
        if not nuovo.is_file():
            azioni.append(f"scarica {asset.nome} e verifica SHA-256")
        if attivo:
            azioni.append("snapshot di ogni collection, poi riavvio sugli stessi dati")
        azioni.append("la versione vecchia si rimuove solo se /readyz risponde")
        return _PianoSync("aggiorna", asset, url, porta, nuovo, vecchie, attivo, stato.version, vecchio_bin, tuple(azioni))

    @staticmethod
    def _snapshot(ctx: Ctx, url: str) -> tuple[int, str | None]:
        """One snapshot per collection [DEDOTTO: API snapshot per collection]. Returns (count, error)."""
        r = ctx.http("GET", f"{url}/collections", None)
        if r is None or r[0] != 200:
            return 0, "l'elenco delle collection non è disponibile"
        try:
            nomi = [c["name"] for c in json.loads(r[1])["result"]["collections"]]
        except (ValueError, KeyError, TypeError):
            return 0, "la risposta di Qdrant sulle collection non è valida"
        fatti = 0
        for nome in nomi:
            r = ctx.http("POST", f"{url}/collections/{quote(str(nome), safe='')}/snapshots?wait=true", None, TIMEOUT_SNAPSHOT)
            if r is None or r[0] != 200:
                return fatti, f"lo snapshot della collection {nome} non è riuscito"
            fatti += 1
        return fatti, None

    def _aggiorna(self, ctx: Ctx, piano: _PianoSync) -> Esito:
        qdir = ctx.paths.qdrant
        messaggi: list[str] = []
        if not piano.nuovo.is_file():
            errore = S5Qdrant._installa(ctx, piano.asset, piano.nuovo)
            if errore:
                return errore
            messaggi.append(f"Qdrant {piano.asset.versione} installato in {piano.nuovo.parent}")
        if piano.in_esecuzione:
            fatti, errore = self._snapshot(ctx, piano.url)
            if errore:
                return Esito(
                    ERRORE,
                    (f"{errore}: Qdrant non è stato toccato",),
                    (f"guarda il log: {ctx.paths.logs / 'qdrant.log'}", "poi rilancia setup.py --sync"),
                )
            messaggi.append(f"snapshot salvati in {ctx.paths.qdrant_snapshots}: {fatti} collection")
        config = testo_config_qdrant(ctx.paths, piano.porta)
        try:
            precedente = ctx.paths.qdrant_config.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            precedente = None
        scritta = False
        try:
            qdrant_ctl.stop(qdir)
            stato = qdrant_ctl.status(qdir, piano.url, managed=True)
            if stato.state != qdrant_ctl.FERMO:
                raise qdrant_ctl.QdrantCtlError(f"Qdrant non si è fermato ({stato.detail or stato.state})")
            if precedente != config:
                fsutil.atomic_write_text(ctx.paths.qdrant_config, config)
                scritta = True
            stato = qdrant_ctl.start(qdir, piano.nuovo, ctx.paths.qdrant_config, piano.url)
            if stato.version not in (None, piano.asset.versione):
                raise qdrant_ctl.QdrantCtlError(f"risponde Qdrant {stato.version}, atteso {piano.asset.versione}")
        except (qdrant_ctl.QdrantCtlError, OSError) as e:
            return self._ripristina(ctx, piano, precedente if scritta else config, scritta, e)
        messaggi.append(f"Qdrant {piano.asset.versione} attivo su {piano.url} (pid {stato.pid})")
        return self._concludi(ctx, piano, messaggi)

    @staticmethod
    def _concludi(ctx: Ctx, piano: _PianoSync, messaggi: list[str]) -> Esito:
        avvisi = [f"avviso: {e}" for v in piano.vecchie if (e := rimuovi(v))]
        rimosse = [v.name for v in piano.vecchie if not v.exists()]
        if rimosse:
            messaggi.append(f"versioni vecchie rimosse: {', '.join(rimosse)}")
        return Esito(OK, tuple(messaggi), avvisi=tuple(avvisi))

    @staticmethod
    def _ripristina(ctx: Ctx, piano: _PianoSync, config_precedente: str | None, scritta: bool, causa: Exception) -> Esito:
        """The new Qdrant did not start: remove it and restart the old one if it was running."""
        qdir = ctx.paths.qdrant
        messaggi = [f"l'aggiornamento a Qdrant {piano.asset.versione} non è riuscito:", *str(causa).splitlines()]
        try:
            qdrant_ctl.stop(qdir)
        except qdrant_ctl.QdrantCtlError:
            pass
        residuo = rimuovi(piano.nuovo.parent)
        if residuo:
            messaggi.append(f"il nuovo binario non è stato rimosso: {residuo}")
        if scritta:
            if config_precedente is None:
                ctx.paths.qdrant_config.unlink(missing_ok=True)
            else:
                fsutil.atomic_write_text(ctx.paths.qdrant_config, config_precedente)
        rimedi = [f"snapshot delle collection: {ctx.paths.qdrant_snapshots}", f"log di Qdrant: {ctx.paths.logs / 'qdrant.log'}"]
        if piano.vecchio_bin is None:
            messaggi.append("Qdrant era fermo e resta fermo")
            return Esito(ERRORE, tuple(messaggi), tuple(rimedi))
        try:
            qdrant_ctl.start(qdir, piano.vecchio_bin, ctx.paths.qdrant_config, piano.url)
        except (qdrant_ctl.QdrantCtlError, OSError) as e:
            messaggi.append(f"anche il riavvio di Qdrant {piano.versione_attiva} è fallito: {e}".splitlines()[0])
            rimedi.append("i dati possono essere stati migrati: ripristinali dagli snapshot (API di Qdrant) con la versione indicata")
            return Esito(ERRORE, tuple(messaggi), tuple(rimedi))
        messaggi.append(f"ripristinato Qdrant {piano.versione_attiva} su {piano.url}")
        return Esito(ERRORE, tuple(messaggi), tuple(rimedi))


class R1Ambiente(Passo):
    id = "R1"
    titolo = "Rimozione dell'ambiente Python"
    dipende = ("S2",)

    def check(self, ctx: Ctx) -> Esito:
        if ctx.paths.venv.exists():
            return Esito(DA_FARE, ("l'ambiente Python sarà ricreato da zero",))
        return Esito(OK, ("l'ambiente Python non esiste: lo crea S3",))

    def apply(self, ctx: Ctx) -> Esito:
        ctx.paths.venv_marker.unlink(missing_ok=True)  # an interrupted repair must not look aligned
        errore = rimuovi(ctx.paths.venv)
        if errore:
            return Esito(
                ERRORE,
                ("l'ambiente Python non si può rimuovere (file in uso?):", errore),
                ("chiudi le sessioni di Copilot, la dashboard e i server MCP che lo usano, poi rilancia --repair",),
            )
        return Esito(OK, ("ambiente Python rimosso",))


class R2Binario(Passo):
    id = "R2"
    titolo = "Verifica del binario di Qdrant"
    dipende = ("S2",)

    @staticmethod
    def _contesto(ctx: Ctx):
        """(asset, binary, status) or an ``Esito`` when there is nothing to verify or it cannot proceed."""
        infra = ctx.infra()
        if not infra.managed:
            return Esito(OK, ("Qdrant esterno: nulla da verificare",))
        try:
            asset = asset_qdrant(ctx)
            stato = qdrant_ctl.status(ctx.paths.qdrant, infra.url(ctx.opts.qdrant_port), managed=True)
        except (ValueError, qdrant_ctl.QdrantCtlError) as e:
            return Esito(ERRORE, (str(e),), ("reinstalla il plugin, oppure usa infra.qdrant.managed: no",))
        if stato.state == qdrant_ctl.ATTIVO and stato.ready and stato.version not in (None, asset.versione):
            return Esito(
                ERRORE,
                (f"Qdrant {stato.version} è attivo, ma il plugin fissa la versione {asset.versione}",),
                ("setup.py --sync: aggiorna Qdrant con uno snapshot dei dati",),
            )
        return asset, ctx.paths.qdrant_version_dir(asset.versione) / asset.binario, stato

    def check(self, ctx: Ctx) -> Esito:
        contesto = self._contesto(ctx)
        if isinstance(contesto, Esito):
            return contesto
        asset, binario, _ = contesto
        if not binario.is_file():
            return Esito(OK, (f"il binario di Qdrant {asset.versione} manca: lo installa S5",))
        r = ctx.esegui([str(binario), "--version"], timeout=30.0)
        if r.returncode == 0 and asset.versione in f"{r.stdout} {r.stderr}":
            return Esito(OK, (f"binario di Qdrant {asset.versione} verificato",))
        return Esito(DA_FARE, (f"il binario di Qdrant {asset.versione} non risponde: sarà reinstallato",))

    def apply(self, ctx: Ctx) -> Esito:
        contesto = self._contesto(ctx)
        if isinstance(contesto, Esito):
            return contesto
        asset, binario, stato = contesto
        if stato.state == qdrant_ctl.ATTIVO:
            return Esito(
                ERRORE,
                ("il binario non risponde, ma Qdrant è attivo con quel binario: non lo tolgo",),
                ("ferma Qdrant (setup.py --uninstall), poi rilancia --repair",),
            )
        errore = rimuovi(binario.parent)
        if errore:
            return Esito(ERRORE, ("il binario danneggiato non si può rimuovere:", errore), ("chiudi ciò che lo usa e rilancia --repair",))
        return Esito(OK, (f"binario rimosso: S5 reinstalla Qdrant {asset.versione}",))


# --- --uninstall and --purge (ST-11) -------------------------------------------


def _ferma_qdrant(ctx: Ctx, *, storage_libero: bool) -> str | None:
    """Stop the Qdrant of the plugin. Returns the error, or None. ``storage_libero``: also demand that the port is free."""
    if not ctx.paths.qdrant.is_dir():
        return None
    try:
        qdrant_ctl.stop(ctx.paths.qdrant)
        infra = ctx.infra()
        if not infra.managed:
            return None
        stato = qdrant_ctl.status(ctx.paths.qdrant, infra.url(ctx.opts.qdrant_port), managed=True)
    except (qdrant_ctl.QdrantCtlError, OSError) as e:
        return str(e)
    if stato.state == qdrant_ctl.ATTIVO:
        return "Qdrant è ancora attivo"
    if stato.state == qdrant_ctl.ESTRANEO and storage_libero:
        return (
            f"la porta di Qdrant è occupata da un processo che il setup non riconosce: non posso garantire che i dati non siano in uso. "
            f"Chiudilo, oppure indica la porta giusta con --qdrant-port N"
        )
    return None


def _controlla_purge(ctx: Ctx) -> str | None:
    """Reasons to refuse deleting ``LIMET2_HOME``, or None [DEDOTTO: guards against a wrong LIMET2_HOME]."""
    home = ctx.paths.home
    if _e_collegamento(home):
        return f"{home} è un collegamento: non lo seguo per cancellare"
    try:
        reale = home.resolve(strict=True)
        utente = Path.home().resolve()
        plugin = ctx.plugin_dir.resolve()
    except (OSError, RuntimeError) as e:
        return f"percorso non verificabile: {e}"
    if not reale.is_dir():
        return f"{home} non è una cartella"
    if reale.parent == reale:
        return f"{home} è la radice di un disco"
    if reale == utente or reale in utente.parents:
        return f"{home} è la cartella dell'utente o ne contiene una parte"
    if reale == plugin or reale in plugin.parents:
        return f"{home} contiene il plugin"
    ha_config = (home / "config.yaml").is_file() or (home / "setup.lock").is_file()
    ha_layout = any((home / p.name).is_dir() for p in ctx.paths.directories())
    if not (ha_config and ha_layout):
        return f"{home} non sembra una cartella dati di LIMET2-Copilot (mancano config.yaml e le cartelle del setup)"
    return None


def _conferme(ctx: Ctx) -> bool:
    nome = ctx.paths.home.name
    ctx.log.scrivi(f"ATTENZIONE: --purge cancella TUTTA la cartella {ctx.paths.home.resolve()}")
    ctx.log.scrivi("Contiene configurazione, segreti, registry dei progetti e i dati di Qdrant (knowledge base). Non si può annullare.")
    try:
        if ctx.chiedi(f"Per continuare scrivi il nome della cartella ({nome}): ").strip() != nome:
            return False
        return ctx.chiedi("Ultima conferma: scrivi CANCELLA: ").strip() == "CANCELLA"
    except (EOFError, KeyboardInterrupt):
        return False


def _cancella_home(ctx: Ctx) -> int:
    home = ctx.paths.home
    errore = _controlla_purge(ctx)  # the folder may have changed during the questions
    if errore:
        ctx.log.scrivi(f"ERRORE: {errore}. Non è stato cancellato nulla.")
        return EXIT_ERRORE
    errore = _ferma_qdrant(ctx, storage_libero=True)
    if errore:
        ctx.log.scrivi(f"ERRORE: Qdrant non è fermo: {errore}. Non è stato cancellato nulla.")
        return EXIT_ERRORE
    ctx.log.scollega()
    residui = []
    for voce in sorted(home.iterdir(), key=lambda p: p.name == ctx.paths.setup_lock.name):  # the lock goes last
        errore = rimuovi(voce)
        if errore:
            residui.append(errore)
    if not residui:
        try:
            home.rmdir()
        except OSError as e:
            residui.append(f"{home}: {e}")
    if residui:
        ctx.log.scrivi(f"ERRORE: non tutto è stato cancellato ({len(residui)} voci):")
        for r in residui[:5]:
            ctx.log.scrivi(f"        {r}")
        ctx.log.scrivi("        rimedio: chiudi le sessioni di Copilot, la dashboard e ogni programma che usa la cartella, poi rilancia")
        return EXIT_ERRORE
    ctx.log.scrivi(f"Cancellata la cartella {home}")
    return EXIT_OK


def disinstalla(ctx: Ctx) -> int:
    """``--uninstall``: stop Qdrant, remove ``venv/`` and the Qdrant binaries; keep the user data. ``--purge``: delete everything."""
    paths = ctx.paths
    if not paths.home.is_dir():
        ctx.log.scrivi(f"Nulla da disinstallare: {paths.home} non esiste")
        return EXIT_OK
    if ctx.opts.purge:
        if not ctx.interattivo():
            ctx.log.scrivi(
                "Doppia conferma richiesta: --purge chiede due conferme scritte nel terminale e --yes non le sostituisce. "
                "Non è stato cancellato nulla."
            )
            return EXIT_ERRORE
        errore = _controlla_purge(ctx)
        if errore:
            ctx.log.scrivi(f"Rifiutato: {errore}. Non è stato cancellato nulla.")
            return EXIT_ERRORE
    try:
        prendi_lock(ctx)
        if ctx.opts.purge:
            if not _conferme(ctx):
                ctx.log.scrivi("Annullato: non è stato cancellato nulla.")
                return EXIT_ERRORE
            return _cancella_home(ctx)
        if paths.logs.is_dir():
            ctx.log.collega(paths.logs / f"setup-{datetime.now():%Y%m%d-%H%M%S}.log")
        errore = _ferma_qdrant(ctx, storage_libero=False)
        if errore:
            ctx.log.scrivi(f"ERRORE: Qdrant non si è fermato: {errore}. Non è stato rimosso nulla.")
            return EXIT_ERRORE
        da_rimuovere = [paths.venv] if paths.venv.exists() or _e_collegamento(paths.venv) else []
        da_rimuovere += versioni_qdrant(ctx) + residui_qdrant(ctx)
        if not da_rimuovere:
            ctx.log.scrivi("Nulla da rimuovere: venv e binari di Qdrant non ci sono.")
            return EXIT_OK
        residui = []
        for voce in da_rimuovere:
            errore = rimuovi(voce)
            if errore:
                residui.append(errore)
            else:
                ctx.log.scrivi(f"rimosso: {voce}")
        if residui:
            ctx.log.scrivi("ERRORE: non tutto è stato rimosso:")
            for r in residui:
                ctx.log.scrivi(f"        {r}")
            ctx.log.scrivi("        rimedio: chiudi le sessioni di Copilot, la dashboard e i server MCP, poi rilancia --uninstall")
            return EXIT_ERRORE
        conservati = [p for p in (paths.config, paths.projects, paths.secrets, paths.qdrant_storage, paths.qdrant_snapshots) if p.exists()]
        ctx.log.scrivi("Conservati i dati: " + ", ".join(p.name for p in conservati) if conservati else "Nessun dato da conservare.")
        ctx.log.scrivi("Per toglierli anche: setup.py --uninstall --purge. Poi: copilot plugin uninstall limet2-copilot@limet2-marketplace")
        return EXIT_OK
    finally:
        rilascia_lock(ctx)


PASSI: tuple[Passo, ...] = (
    S1Prerequisiti(),
    S2Cartelle(),
    S3Venv(),
    S4Graphify(),
    S5Qdrant(),
    S6Ollama(),
    S7Configurazione(),
    S8Riepilogo(),
)


def _con_dipendenza(passo: Passo, *extra: str) -> Passo:
    passo.dipende = (*passo.dipende, *extra)
    return passo


def passi_per_modo(modo: str | None) -> tuple[Passo, ...]:
    """Fresh step objects for ``--sync`` and ``--repair``; ``--check`` and the default run use ``PASSI``."""
    if modo == "sync":  # S6 and S7 do not run: configuration and data stay as they are
        return (S1Prerequisiti(), S2Cartelle(), S3Venv(), S4Graphify(), S9Qdrant(), S8Riepilogo())
    if modo == "repair":
        return (
            S1Prerequisiti(),
            S2Cartelle(),
            R1Ambiente(),
            _con_dipendenza(S3Venv(), "R1"),
            S4Graphify(),
            R2Binario(),
            _con_dipendenza(S5Qdrant(), "R2"),
            S8Riepilogo(),
        )
    return PASSI


# --- runner --------------------------------------------------------------------


def _mostra(ctx: Ctx, passo: Passo, esito: Esito) -> None:
    ctx.log.scrivi(f"[{passo.id}] {esito.stato:<8} {passo.titolo}")
    for m in esito.messaggi:
        ctx.log.scrivi(f"        {m}")
    for r in esito.rimedi:
        ctx.log.scrivi(f"        rimedio: {r}")
    for a in esito.avvisi:
        ctx.log.scrivi(f"        {a}")


def esegui_passi(ctx: Ctx, passi: Sequence[Passo] | None = None) -> int:
    try:
        return _esegui_passi(ctx, PASSI if passi is None else passi)
    finally:
        rilascia_lock(ctx)


def _esegui_passi(ctx: Ctx, passi: Sequence[Passo]) -> int:
    esiti: dict[str, Esito] = {}
    da_fare: list[str] = []
    solo_lettura = ctx.opts.modo == "check"
    for passo in passi:
        bloccante = next((d for d in passo.dipende if esiti.get(d) and esiti[d].stato in (ERRORE, SALTATO)), None)
        if bloccante and not solo_lettura:
            esito = Esito(SALTATO, (f"saltato: {bloccante} non è riuscito",))
        else:
            esito = passo.check(ctx)
            if esito.stato == DA_FARE:
                da_fare.append(passo.id)
            if not solo_lettura and esito.stato != ERRORE and (esito.stato == DA_FARE or passo.sempre_applica):
                esito = passo.apply(ctx)
        esiti[passo.id] = esito
        ctx.esiti[passo.id] = (passo.titolo, esito)
        _mostra(ctx, passo, esito)
    errori = [p.id for p in passi if esiti[p.id].stato == ERRORE]
    if errori:
        ctx.log.scrivi(f"Esito: ERRORE ({', '.join(errori)})")
        return EXIT_ERRORE
    if solo_lettura:
        ctx.log.scrivi("Esito: nessuna azione fatta (--check)")
    else:
        ctx.log.scrivi("Esito: OK" if da_fare else "Esito: OK, nulla da fare")
    return EXIT_OK


def main(
    argv: Sequence[str] | None = None,
    *,
    home: Path | None = None,
    **override,
) -> int:
    """Entry point. ``override`` replaces ``Ctx`` fields (tests inject ``run``, ``http``, ...)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    opzioni = analizza(argv)
    try:
        radice = home if home is not None else home_mod.resolve()
    except home_mod.HomeError as e:
        print(f"LIMET2_HOME non valido: {e}", file=sys.stderr)
        return EXIT_OPZIONI
    playground_pid = None
    playground_home = radice if os.environ.get("L2C_PG_SETUP") == "1" else None
    try:
        if playground_home is not None:
            playground = importlib.import_module("limet2.playground")

            playground.register_setup_process(playground_home)
            playground_pid = os.getpid()
        ctx = Ctx(paths=home_mod.paths(radice), opts=opzioni, log=Log(), **override)
        ctx.log.scrivi(f"Setup LIMET2-Copilot - cartella dati: {radice}")
        try:
            if opzioni.modo == "uninstall":
                return disinstalla(ctx)
            return esegui_passi(ctx, passi_per_modo(opzioni.modo))
        except SetupInCorso as e:
            print(f"{e}. Se non è vero, cancella {ctx.paths.setup_lock}", file=sys.stderr)
            return EXIT_IN_CORSO
    finally:
        if playground_home is not None and playground_pid is not None:
            playground = importlib.import_module("limet2.playground")

            playground.release_setup_process(playground_home, playground_pid)


if __name__ == "__main__":
    sys.exit(main())
