"""Background jobs of the dashboard (DB-03, TB-24): a child process, a state file and a log.

Layout under ``<home>/jobs``: ``<id>/job.json`` (owned by the parent process only),
``<id>/progress.json`` (written by the child, merged on read, so the two writers never
race), ``<id>/log.txt`` (stdout and stderr of the child) and ``locks/<key>.lock``.

Standard library only (plus the process helpers of ``qdrant_ctl``).
"""

from __future__ import annotations

import codecs
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from limet2 import home as home_mod
from limet2.fsutil import atomic_write_text
from limet2.qdrant_ctl import process_alive

QUEUED, RUNNING, OK, ERROR, CANCELLED, INTERRUPTED = "in coda", "in corso", "ok", "errore", "annullato", "interrotto"
ACTIVE = (QUEUED, RUNNING)
KEEP = 20
ENV_JOB_DIR = "LIMET2_JOB_DIR"
_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")
_PROGRESS = "@@progress"
_BARRIER = "barrier.json"


class JobError(Exception):
    """A job request that cannot be served."""


class JobNotFound(JobError):
    pass


class JobCancellationWon(JobError):
    """The lifecycle job learned that cancellation won before mutation."""


class JobBusy(JobError):
    """Another job holds the lock of the same project."""

    def __init__(self, active_id: str, key: str):
        super().__init__(f"c'è già il job {active_id} in corso per {key}")
        self.active_id = active_id


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path: Path, data: Mapping[str, Any]) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def claim_playground_mutation(environ: Mapping[str, str] | None = None) -> bool:
    """Atomically decide whether a lifecycle job may mutate; False outside a job."""
    folder_value = (os.environ if environ is None else environ).get(ENV_JOB_DIR)
    if not folder_value:
        return False
    path = Path(folder_value) / _BARRIER
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        existing = _read_json(path) or {}
        if existing.get("state") == "cancelled":
            raise JobCancellationWon("cancel del job acquisito prima della mutazione")
        if existing.get("state") != "mutating":
            raise JobError("barriera lifecycle non valida")
        return True
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump({"state": "mutating", "pid": os.getpid()}, stream)
    return True


def claim_playground_cancel(folder: Path) -> None:
    """Win cancellation before mutation, or reject it once mutation owns the barrier."""
    path = Path(folder) / _BARRIER
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        owner = (_read_json(path) or {}).get("state")
        if owner == "mutating":
            raise JobError("mutazione playground già avviata: il job non è cancellabile")
        if owner == "cancelled":
            raise JobError("richiesta di cancel già acquisita")
        raise JobError("barriera lifecycle non valida")
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump({"state": "cancelled", "pid": os.getpid()}, stream)


def report_progress(phase: str, n: int | None = None, total: int | None = None, *, environ: Mapping[str, str] | None = None) -> None:
    """Child side: record the phase and the n/N progress of the current job.

    Without a job (the command runs from a terminal) nothing is written. The same
    information goes to stdout, so it also shows in the log.
    """
    line = f"{_PROGRESS} phase={phase}" + (f" n={n} total={total}" if n is not None and total is not None else "")
    print(line, flush=True)
    folder = (os.environ if environ is None else environ).get(ENV_JOB_DIR)
    if folder:
        _write_json(Path(folder) / "progress.json", {"phase": phase, "n": n, "total": total})


def _terminate_tree(pid: int) -> None:
    """Kill the process and its children. Arguments are a list: nothing goes through a shell."""
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass
        return
    import signal

    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


class JobStore:
    def __init__(self, home: Path, *, keep: int = KEEP):
        self.home = Path(home)
        self.keep = keep
        self.root = home_mod.paths(self.home).jobs
        self._mutex = threading.RLock()
        self._threads: dict[str, threading.Thread] = {}

    # -- reading ---------------------------------------------------------------------

    def _dir(self, job_id: str) -> Path:
        if not isinstance(job_id, str) or not _ID.match(job_id):
            raise JobNotFound(f"job sconosciuto: {job_id!r}")
        return self.root / job_id

    def _load(self, folder: Path) -> dict[str, Any]:
        data = _read_json(folder / "job.json")
        if data is None or data.get("id") != folder.name:
            return {"id": folder.name, "stato": INTERRUPTED, "errore": "job.json illeggibile"}
        progress = _read_json(folder / "progress.json") or {}
        data.update({"fase": progress.get("phase"), "n": progress.get("n"), "totale": progress.get("total")})
        return data

    def get(self, job_id: str) -> dict[str, Any]:
        folder = self._dir(job_id)
        if not folder.is_dir():
            raise JobNotFound(f"job sconosciuto: {job_id}")
        return self._load(folder)

    def list(self) -> list[dict[str, Any]]:
        """Newest first. An unreadable job shows as interrupted and never breaks the list."""
        if not self.root.is_dir():
            return []
        folders = sorted((f for f in self.root.iterdir() if f.is_dir() and _ID.match(f.name)), reverse=True)
        return [self._load(f) for f in folders]

    def log(self, job_id: str, offset: int = 0) -> tuple[str, int]:
        """Text written after ``offset`` (bytes) and the next offset. A split UTF-8 character waits."""
        folder = self._dir(job_id)
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise JobError("offset: intero maggiore o uguale a 0")
        path = folder / "log.txt"
        try:
            size = path.stat().st_size
            if offset >= size:
                return "", size
            with path.open("rb") as f:
                f.seek(offset)
                chunk = f.read()
        except OSError:
            return "", 0
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        text = decoder.decode(chunk, final=False)
        pending = len(decoder.getstate()[0])
        return text, offset + len(chunk) - pending

    # -- writing ---------------------------------------------------------------------

    def _save(self, folder: Path, data: Mapping[str, Any]) -> None:
        clean = {k: v for k, v in data.items() if k not in ("fase", "n", "totale")}
        _write_json(folder / "job.json", clean)

    def _lock_path(self, key: str) -> Path:
        return self.root / "locks" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', key)}.lock"

    def _acquire(self, key: str, job_id: str) -> None:
        path = self._lock_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                holder = (_read_json(path) or {}).get("id")
                if holder and self._is_active(holder):
                    raise JobBusy(holder, key) from None
                path.unlink(missing_ok=True)  # stale: the holder is gone
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"id": job_id}, f)
            return
        raise JobBusy("?", key)

    def _is_active(self, job_id: str) -> bool:
        try:
            job = self.get(job_id)
        except JobNotFound:
            return False
        if job.get("stato") not in ACTIVE:
            return False
        pid = job.get("pid")
        return pid is None or process_alive(pid)

    def _release(self, key: str, job_id: str) -> None:
        path = self._lock_path(key)
        if (_read_json(path) or {}).get("id") == job_id:
            path.unlink(missing_ok=True)

    def start(self, kind: str, project: str | None, argv: Sequence[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None) -> dict[str, Any]:
        """Start ``argv`` (a list, never a shell string) as a job. One active job per project."""
        if not argv or not all(isinstance(a, str) for a in argv):
            raise JobError("argv: elenco non vuoto di stringhe")
        key = project or f"_{kind}"
        job_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
        folder = self.root / job_id
        with self._mutex:
            self._acquire(key, job_id)
            try:
                folder.mkdir(parents=True)
                job = {"id": job_id, "tipo": kind, "progetto": project, "stato": QUEUED, "inizio": _now(),
                       "fine": None, "codice": None, "pid": None, "lock": key}
                self._save(folder, job)
                env = dict(env if env is not None else os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", **{ENV_JOB_DIR: str(folder)})
                kwargs: dict[str, Any] = {}
                if os.name == "nt":
                    kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
                else:
                    kwargs["start_new_session"] = True
                with (folder / "log.txt").open("ab") as log:
                    proc = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                            cwd=cwd, env=env, **kwargs)
                job.update(stato=RUNNING, pid=proc.pid)
                self._save(folder, job)
            except BaseException as e:
                self._release(key, job_id)
                if folder.is_dir():
                    shutil.rmtree(folder, ignore_errors=True)
                if isinstance(e, OSError):
                    raise JobError(f"avvio non riuscito: {e}") from e
                raise
            thread = threading.Thread(target=self._watch, args=(job_id, proc, key), daemon=True)
            self._threads[job_id] = thread
            thread.start()
        self._prune()
        return self.get(job_id)

    def _watch(self, job_id: str, proc: subprocess.Popen, key: str) -> None:
        code = proc.wait()
        with self._mutex:
            folder = self.root / job_id
            job = _read_json(folder / "job.json")
            if job is not None and job.get("stato") == RUNNING:
                job.update(stato=OK if code == 0 else ERROR, codice=code, fine=_now())
                self._save(folder, job)
            self._release(key, job_id)

    def wait(self, job_id: str, timeout: float = 30) -> dict[str, Any]:
        """Block until the watcher of a job started by this store ends (used by tests and the CLI)."""
        thread = self._threads.get(job_id)
        if thread is not None:
            thread.join(timeout)
        return self.get(job_id)

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._mutex:
            folder = self._dir(job_id)
            if not folder.is_dir():
                raise JobNotFound(f"job sconosciuto: {job_id}")
            job = _read_json(folder / "job.json")
            if job is None or job.get("stato") not in ACTIVE:
                raise JobError(f"il job {job_id} è già concluso")
            if job.get("tipo") == "playground":
                claim_playground_cancel(folder)
                progress = _read_json(folder / "progress.json") or {}
                if progress.get("phase") == "mutating":
                    raise JobError(
                        f"il job {job_id} non è cancellabile: mutazione playground già avviata"
                    )
            job.update(stato=CANCELLED, fine=_now())
            self._save(folder, job)  # first the state, so the watcher cannot report an error
            if isinstance(job.get("pid"), int):
                _terminate_tree(job["pid"])
            self._release(job.get("lock") or job.get("progetto") or "", job_id)
        return self.get(job_id)

    def reconcile(self) -> list[str]:
        """After a restart: an active job whose process is gone becomes ``interrotto``."""
        fixed: list[str] = []
        with self._mutex:
            for folder in sorted(f for f in self.root.iterdir() if f.is_dir() and _ID.match(f.name)) if self.root.is_dir() else []:
                job = _read_json(folder / "job.json")
                if job is None or job.get("stato") not in ACTIVE:
                    continue
                if isinstance(job.get("pid"), int) and process_alive(job["pid"]):
                    continue
                job.update(stato=INTERRUPTED, fine=_now())
                self._save(folder, job)
                self._release(job.get("lock") or job.get("progetto") or "", folder.name)
                fixed.append(folder.name)
        return fixed

    def _prune(self) -> None:
        """Keep the newest ``keep`` jobs; never delete one that is still active."""
        with self._mutex:
            for job in self.list()[self.keep :]:
                if job.get("stato") in ACTIVE:
                    continue
                shutil.rmtree(self.root / job["id"], ignore_errors=True)
                self._threads.pop(job["id"], None)
