"""LIMET2-Copilot setup: base (ST-03, ST-04, ST-05).

Run with ``uv run --no-project --no-config --managed-python --python 3.12 setup.py``.
Standard library only, plus the stdlib-only modules ``limet2.home`` and
``limet2.qdrant_ctl``: it runs before any virtual environment exists.

Steps are ``Step`` objects with ``check(ctx)`` (read only) and ``apply(ctx)``. External
commands and HTTP go through ``ctx.run`` and ``ctx.http`` so tests can replace them.
This module holds S1 (prerequisites), S2 (folders, lock, log), S3 (uv sync) and S4
(Graphify check and environment marker); the later steps plug into ``PASSI``.

Exit codes: 0 all steps OK; 1 at least one step in ERRORE; 2 invalid options or
environment; 3 another setup is running.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Sequence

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
    parser.add_argument("--qdrant-port", type=_porta, metavar="N", help=f"porta di Qdrant ({PORTA_MIN}-{PORTA_MAX})")
    args = parser.parse_args(argv)
    if args.purge and args.modo != "uninstall":
        parser.error("--purge si usa solo con --uninstall")
    return Opzioni(args.modo, args.purge, args.yes, args.qdrant_port)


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


def richiesta_http(metodo: str, url: str, corpo: bytes | None = None) -> tuple[int, bytes] | None:
    """HTTP request to a local or external service, with the proxy settings of the user."""
    import urllib.error
    import urllib.request

    richiesta = urllib.request.Request(url, data=corpo, method=metodo)
    try:
        with urllib.request.urlopen(richiesta, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return None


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

    def esegui(
        self, cmd: Sequence[str], extra_env: Mapping[str, str] | None = None, timeout: float | None = None
    ) -> Risultato:
        env = None if extra_env is None else {**os.environ, **extra_env}
        opzioni = {} if timeout is None else {"timeout": timeout}
        r = self.run(cmd, env, **opzioni)
        self.log.solo_file(f"$ {' '.join(cmd)} -> {r.returncode}")
        return r


# --- S1: prerequisites (ST-04) -------------------------------------------------


def chiave_piattaforma(system: str, machine: str) -> str:
    sistema = {"windows": "windows", "linux": "linux", "darwin": "macos"}.get(system.lower(), system.lower())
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

        problema = self._piattaforma(ctx)
        if problema:
            problemi.append(problema[0])
            rimedi.append(problema[1])

        porta = ctx.opts.qdrant_port or PORTA_QDRANT
        if not ctx.port_free(porta):
            if not self._qdrant_nostro(ctx, porta):
                problemi.append(f"porta {porta} occupata")
                rimedi.append(f"libera la porta oppure scegline un'altra con --qdrant-port N ({PORTA_MIN}-{PORTA_MAX})")
        if not ctx.port_free(PORTA_DASHBOARD):
            problemi.append(f"porta {PORTA_DASHBOARD} occupata")
            rimedi.append(f"libera la porta {PORTA_DASHBOARD} oppure cambia general.dashboard.port in config.yaml")

        if ctx.esegui(["copilot", "--version"]).returncode != 0:
            avvisi.append("avviso: GitHub Copilot CLI (`copilot`) non trovato nel PATH")

        if problemi:
            return Esito(ERRORE, tuple(problemi), tuple(rimedi), tuple(avvisi))
        return Esito(OK, ("prerequisiti soddisfatti",), (), tuple(avvisi))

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


PASSI: tuple[Passo, ...] = (S1Prerequisiti(), S2Cartelle(), S3Venv(), S4Graphify())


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
    ctx = Ctx(paths=home_mod.paths(radice), opts=opzioni, log=Log(), **override)

    if opzioni.modo in ("sync", "repair", "uninstall"):
        ctx.log.scrivi(f"la modalità --{opzioni.modo} non è ancora disponibile")
        return EXIT_ERRORE
    ctx.log.scrivi(f"Setup LIMET2-Copilot - cartella dati: {radice}")
    try:
        return esegui_passi(ctx)
    except SetupInCorso as e:
        print(f"{e}. Se non è vero, cancella {ctx.paths.setup_lock}", file=sys.stderr)
        return EXIT_IN_CORSO


if __name__ == "__main__":
    sys.exit(main())
