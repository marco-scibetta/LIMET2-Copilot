"""Background jobs (T62, DB-03): states, log, lock per project, cancellation, restart recovery."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from limet2 import jobs

LIB = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "lib"
PY = sys.executable
SLEEP = [PY, "-c", "import time; time.sleep(60)"]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(LIB))
    s = jobs.JobStore(tmp_path / "home l2c è")
    yield s
    for job in s.list():  # never leave a sleeping child behind
        if job.get("stato") in jobs.ACTIVE:
            try:
                s.cancel(job["id"])
            except jobs.JobError:
                pass


def run(store, argv, project="p", **kw):
    return store.wait(store.start("test", project, argv, **kw)["id"], 30)


def test_job_ok_con_tutti_i_campi(store):
    job = run(store, [PY, "-c", "print('ciao è')"])
    assert job["stato"] == jobs.OK and job["codice"] == 0
    assert job["tipo"] == "test" and job["progetto"] == "p"
    assert job["inizio"] and job["fine"] and isinstance(job["pid"], int)
    assert store.log(job["id"])[0].strip() == "ciao è"
    on_disk = json.loads((store.root / job["id"] / "job.json").read_text(encoding="utf-8"))
    assert on_disk["stato"] == jobs.OK and "fase" not in on_disk


def test_codice_di_uscita_diverso_da_zero_e_errore(store):
    job = run(store, [PY, "-c", "import sys; print('boom'); sys.exit(3)"])
    assert (job["stato"], job["codice"]) == (jobs.ERROR, 3)
    assert "boom" in store.log(job["id"])[0]


def test_fase_e_avanzamento_sono_visibili_mentre_il_job_gira(store):
    code = "from limet2.jobs import report_progress as r; import time; r('embed', 2, 5); time.sleep(60)"
    job = store.start("test", "p", [PY, "-c", code])
    deadline = time.time() + 20
    while time.time() < deadline and store.get(job["id"]).get("n") is None:
        time.sleep(0.1)
    seen = store.get(job["id"])
    assert (seen["stato"], seen["fase"], seen["n"], seen["totale"]) == (jobs.RUNNING, "embed", 2, 5)
    assert "@@progress phase=embed n=2 total=5" in store.log(job["id"])[0]


def test_report_progress_senza_job_non_scrive_file(tmp_path, capsys):
    jobs.report_progress("x", 1, 2, environ={})
    assert "@@progress phase=x n=1 total=2" in capsys.readouterr().out
    jobs.report_progress("solo fase", environ={})
    assert "n=" not in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_log_incrementale_con_offset(store):
    job = run(store, [PY, "-c", "print('uno'); print('due')"])
    text, nxt = store.log(job["id"], 0)
    assert text.splitlines() == ["uno", "due"]
    assert store.log(job["id"], nxt) == ("", nxt)
    assert store.log(job["id"], nxt + 500) == ("", nxt)  # beyond the end: nothing, not an error
    start_due = (store.root / job["id"] / "log.txt").read_bytes().index(b"due")
    assert store.log(job["id"], start_due) == ("due" + text.split("due")[1], nxt)
    for bad in (-1, "3", True):
        with pytest.raises(jobs.JobError):
            store.log(job["id"], bad)


def test_log_non_spezza_un_carattere_utf8(store):
    job = run(store, [PY, "-c", "pass"])
    log = store.root / job["id"] / "log.txt"
    log.write_bytes(b"a\xc3")
    assert store.log(job["id"], 0) == ("a", 1)
    log.write_bytes(b"a\xc3\xa8")
    assert store.log(job["id"], 1) == ("è", 3)


def test_un_solo_job_per_progetto_ma_progetti_diversi_in_parallelo(store):
    first = store.start("test", "alfa", SLEEP)
    with pytest.raises(jobs.JobBusy) as busy:
        store.start("test", "alfa", SLEEP)
    assert busy.value.active_id == first["id"]
    other = store.start("test", "beta", SLEEP)
    assert other["stato"] == jobs.RUNNING
    store.cancel(first["id"])
    again = store.start("test", "alfa", SLEEP)  # the lock is free after the cancel
    assert again["id"] not in (first["id"], other["id"])


def test_lock_di_un_job_morto_e_sostituito(store):
    lock = store._lock_path("p")
    lock.parent.mkdir(parents=True)
    lock.write_text(json.dumps({"id": "20200101-000000-abcdef"}), encoding="utf-8")
    assert run(store, [PY, "-c", "pass"])["stato"] == jobs.OK
    lock.write_text("non json", encoding="utf-8")
    assert run(store, [PY, "-c", "pass"])["stato"] == jobs.OK


def test_il_lock_si_libera_a_fine_job(store):
    run(store, [PY, "-c", "pass"])
    assert not store._lock_path("p").exists()
    run(store, [PY, "-c", "pass"])  # a second job for the same project can start


def test_annullamento_termina_anche_i_figli(store, tmp_path):
    marker = tmp_path / "nipote.txt"
    grandchild = f"import time; time.sleep(4); open({str(marker)!r}, 'w').write('x')"
    parent = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {grandchild!r}]); time.sleep(60)"
    job = store.start("test", "p", [PY, "-c", parent])
    time.sleep(1.5)  # the grandchild exists
    cancelled = store.cancel(job["id"])
    assert cancelled["stato"] == jobs.CANCELLED and cancelled["fine"] and cancelled["codice"] is None
    time.sleep(5)
    assert not marker.exists()
    assert store.wait(job["id"])["stato"] == jobs.CANCELLED  # the watcher must not turn it into an error
    with pytest.raises(jobs.JobError, match="già concluso"):
        store.cancel(job["id"])
    with pytest.raises(jobs.JobNotFound):
        store.cancel("20200101-000000-abcdef")


def test_playground_mutation_barrier_prevents_cancel_after_lock(store):
    job = store.start("playground", "_playground", SLEEP)
    folder = store.root / job["id"]
    assert jobs.claim_playground_mutation(
        {jobs.ENV_JOB_DIR: str(folder)}
    ) is True
    with pytest.raises(jobs.JobError, match="non è cancellabile"):
        store.cancel(job["id"])
    assert store.get(job["id"])["stato"] == jobs.RUNNING


def test_playground_cancel_barrier_wins_before_mutation(store):
    job = store.start("playground", "_playground", SLEEP)
    folder = store.root / job["id"]
    cancelled = store.cancel(job["id"])
    assert cancelled["stato"] == jobs.CANCELLED
    with pytest.raises(jobs.JobCancellationWon, match="prima della mutazione"):
        jobs.claim_playground_mutation({jobs.ENV_JOB_DIR: str(folder)})


def test_reconcile_segna_interrotto_solo_se_il_processo_e_morto(store):
    live = store.start("test", "viva", SLEEP)
    dead = subprocess.Popen([PY, "-c", "pass"])
    dead.wait()
    folder = store.root / "20200101-000000-aaaaaa"
    folder.mkdir()
    (folder / "job.json").write_text(json.dumps(
        {"id": folder.name, "tipo": "t", "progetto": "morta", "stato": jobs.RUNNING, "inizio": "x", "fine": None,
         "codice": None, "pid": dead.pid, "lock": "morta"}), encoding="utf-8")
    assert store.reconcile() == [folder.name]
    assert store.get(folder.name)["stato"] == jobs.INTERRUPTED and store.get(folder.name)["fine"]
    assert store.get(live["id"])["stato"] == jobs.RUNNING
    assert store.reconcile() == []


def test_job_json_troncato_non_rompe_l_elenco(store):
    good = run(store, [PY, "-c", "pass"])
    folder = store.root / "20200101-000000-bbbbbb"
    folder.mkdir()
    (folder / "job.json").write_text('{"id": "20200101-0000', encoding="utf-8")
    listed = {j["id"]: j for j in store.list()}
    assert listed[folder.name]["stato"] == jobs.INTERRUPTED
    assert listed[good["id"]]["stato"] == jobs.OK
    assert store.get(folder.name)["stato"] == jobs.INTERRUPTED
    assert store.reconcile() == []  # an unreadable file is reported, not rewritten


def test_ritenzione_conserva_gli_ultimi_e_non_tocca_un_job_in_corso(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(LIB))
    store = jobs.JobStore(tmp_path / "h", keep=3)

    def fake(name, stato, pid=None):
        folder = store.root / name
        folder.mkdir(parents=True)
        (folder / "job.json").write_text(json.dumps({"id": name, "stato": stato, "pid": pid}), encoding="utf-8")
        (folder / "log.txt").write_text("x", encoding="utf-8")

    fake("20200101-000000-000000", jobs.RUNNING, os.getpid())  # the oldest, still running
    for i in range(1, 5):
        fake(f"2020010{i}-000001-00000{i}", jobs.OK)
    new = run(store, [PY, "-c", "pass"])
    left = sorted(p.name for p in store.root.iterdir() if p.name != "locks")
    assert "20200101-000000-000000" in left  # active: never deleted
    assert new["id"] in left
    assert "20200101-000001-000001" not in left and not (store.root / "20200101-000001-000001").exists()
    assert len([n for n in left if n != "20200101-000000-000000"]) == 3


def test_argomenti_con_spazi_apici_e_ampersand_senza_shell(store):
    tricky = 'a b & "c" ; echo pwned è'
    job = run(store, [PY, "-c", "import sys; print(sys.argv[1])", tricky])
    assert store.log(job["id"])[0].strip() == tricky


def test_id_non_validi_e_cartelle_estranee(store):
    store.root.mkdir(parents=True, exist_ok=True)
    (store.root / "estranea").mkdir()
    assert store.list() == []
    for bad in ("../x", "..", "", "20200101-000000-abcdef/../..", None):
        with pytest.raises(jobs.JobNotFound):
            store.get(bad)
        with pytest.raises(jobs.JobNotFound):
            store.log(bad)


def test_avvio_non_riuscito_non_lascia_tracce(store):
    with pytest.raises(jobs.JobError):
        store.start("test", "p", [])
    with pytest.raises(jobs.JobError):
        store.start("test", "p", ["comando-che-non-esiste-l2c"])
    assert store.list() == [] and not store._lock_path("p").exists()
    assert run(store, [PY, "-c", "pass"])["stato"] == jobs.OK


def test_job_senza_progetto_ha_il_suo_lock_per_tipo(store):
    first = store.start("ollama-pull", None, SLEEP)
    with pytest.raises(jobs.JobBusy):
        store.start("ollama-pull", None, SLEEP)
    assert store.start("graphify", None, SLEEP)["stato"] == jobs.RUNNING
    store.cancel(first["id"])
