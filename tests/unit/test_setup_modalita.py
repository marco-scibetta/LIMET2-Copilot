"""Setup modes --sync, --repair, --uninstall, --purge (ST-11; U31)."""

import hashlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from limet2 import home as home_mod
from limet2 import qdrant_ctl

SETUP = Path(home_mod.PLUGIN_DIR) / "scripts" / "setup.py"
VECCHIA, NUOVA = "1.0.0", "2.0.0"
ASSET = "qdrant-test-windows.zip"
URL = "http://127.0.0.1:6433"


@pytest.fixture(scope="module")
def st():
    spec = importlib.util.spec_from_file_location("limet2_setup_modalita_under_test", SETUP)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop(spec.name, None)


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith(("LIMET2_", "QDRANT__")) or nome.lower() in ("http_proxy", "https_proxy", "no_proxy"):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "dati l2c è"  # spaces and a non-ASCII letter must survive every operation


def zip_con(voci: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for nome, dati in voci.items():
            z.writestr(nome, dati)
    return buffer.getvalue()


def collega(link: Path, destinazione: Path) -> bool:
    """A symlink, or a junction on Windows without the privilege. False if neither can be made."""
    try:
        os.symlink(destinazione, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        return subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(destinazione)], capture_output=True).returncode == 0
    return False


class Amb:
    """A fake plugin, uv, curl, Qdrant process and Qdrant HTTP API, with an injectable terminal."""

    def __init__(self, st, tmp_path, home, monkeypatch):
        self.st, self.home, self.monkeypatch = st, home, monkeypatch
        self.plugin = tmp_path / "plugin"
        self.plugin.mkdir()
        (self.plugin / "uv.lock").write_text("lock-v1", encoding="utf-8")
        (self.plugin / "plugin.json").write_text(json.dumps({"version": "0.1.0"}), encoding="utf-8")
        self.payload = zip_con({"qdrant.exe": b"MZ"})
        lock = {"version": NUOVA, "assets": {"windows-x86_64": {"name": ASSET, "sha256": hashlib.sha256(self.payload).hexdigest()}}}
        (self.plugin / "qdrant.lock").write_text(json.dumps(lock), encoding="utf-8")
        self.in_esecuzione: str | None = None
        self.pronto, self.estraneo = True, False
        self.fallisce_avvio: set[str] = set()
        self.stop_errore: Exception | None = None
        self.stop_inefficace = False  # stop returns, but the process keeps running
        self.avvia_come: dict[str, str] = {}  # binary version -> version the started server reports
        self.versione_binario: str | None = None  # what ``qdrant --version`` prints
        self.eventi: list[str] = []
        self.collection = ["kb_uno", "kb_due"]
        self.snapshot_ok = True
        self.curl_codice = 0
        self.binario_ok = True
        self.sync_codice = 0
        self.tty, self.risposte, self.domande = True, [], []
        self.chiamate: list[list[str]] = []
        monkeypatch.setattr(qdrant_ctl, "status", self._status)
        monkeypatch.setattr(qdrant_ctl, "start", self._start)
        monkeypatch.setattr(qdrant_ctl, "stop", self._stop)

    # --- fake Qdrant ----------------------------------------------------------

    def _status(self, qdir, url, managed=True):
        if self.in_esecuzione is None:
            stato = qdrant_ctl.ESTRANEO if self.estraneo else qdrant_ctl.FERMO
            return qdrant_ctl.QdrantStatus(stato, url)
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=77, version=self.in_esecuzione, ready=self.pronto)

    def _start(self, qdir, binary, config, url, **extra):
        versione = Path(binary).parent.name
        self.eventi.append(f"start {versione}")
        if self.in_esecuzione is not None:
            return self._status(qdir, url)
        if versione in self.fallisce_avvio:
            raise qdrant_ctl.QdrantCtlError(f"Qdrant {versione} non parte")
        self.in_esecuzione = self.avvia_come.get(versione, versione)
        return self._status(qdir, url)

    def _stop(self, qdir, *args, **kwargs):
        self.eventi.append("stop")
        if self.stop_errore:
            raise self.stop_errore
        if self.stop_inefficace:
            return False
        era_attivo = self.in_esecuzione is not None
        self.in_esecuzione = None
        return era_attivo

    def http(self, metodo, url, corpo=None, timeout=10.0):
        if metodo == "GET" and url == f"{URL}/collections":
            elenco = [{"name": n} for n in self.collection]
            return 200, json.dumps({"result": {"collections": elenco}}).encode()
        if metodo == "POST" and "/snapshots" in url:
            if not self.snapshot_ok:
                return 500, b""
            nome = url.split("/collections/")[1].split("/")[0]
            self.eventi.append(f"snapshot {nome}")
            return 200, b"{}"
        raise AssertionError(f"richiesta inattesa: {metodo} {url}")

    # --- fake commands --------------------------------------------------------

    def run(self, cmd, env=None, **opzioni):
        self.chiamate.append(list(cmd))
        nome = Path(cmd[0]).name
        if cmd[0] in ("git", "copilot"):
            return self.st.Risultato(0, "ok", "")
        if cmd[0] == "uv" and cmd[1] == "--version":
            return self.st.Risultato(0, "uv 0.9.5 (abcdef 2025-01-01)", "")
        if cmd[0] == "uv" and cmd[1] == "sync":
            if self.sync_codice == 0:
                self.crea_venv(Path(env["UV_PROJECT_ENVIRONMENT"]))
            return self.st.Risultato(self.sync_codice, "", "errore di rete" if self.sync_codice else "")
        if nome in ("python.exe", "python") and cmd[1] == "-c":
            if "graphifyy" in cmd[2]:
                return self.st.Risultato(0, self.st.GRAPHIFY_VERSIONE + "\n", "")
            return self.st.Risultato(0, "3.12.8\n", "")
        if cmd[0] == "curl":
            if self.curl_codice == 0:
                Path(cmd[cmd.index("-o") + 1]).write_bytes(self.payload)
            return self.st.Risultato(self.curl_codice, "", "")
        if nome in ("qdrant.exe", "qdrant") and cmd[1] == "--version":
            if not self.binario_ok:
                return self.st.Risultato(1, "", "guasto")
            return self.st.Risultato(0, f"qdrant {self.versione_binario or Path(cmd[0]).parent.name}\n", "")
        raise AssertionError(f"comando inatteso: {cmd}")

    def run_vietato(self, cmd, env=None, **opzioni):
        raise AssertionError(f"nessun comando atteso: {cmd}")

    def crea_venv(self, venv: Path):
        scripts = venv / "Scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / "python.exe").write_bytes(b"")
        (scripts / "graphify-mcp.exe").write_bytes(b"")

    # --- terminal ---------------------------------------------------------------

    def chiedi(self, testo):
        self.domande.append(testo)
        risposta = self.risposte.pop(0)
        if isinstance(risposta, BaseException):
            raise risposta
        return risposta

    # --- context and state ------------------------------------------------------

    def override(self, **extra):
        base = dict(
            plugin_dir=self.plugin,
            run=self.run,
            http=self.http,
            port_free=lambda porta: True,
            system="Windows",
            machine="AMD64",
            interattivo=lambda: self.tty,
            chiedi=self.chiedi,
        )
        return {**base, **extra}

    def ctx(self, **opzioni):
        return self.st.Ctx(
            paths=home_mod.paths(self.home),
            opts=self.st.Opzioni(**opzioni),
            log=self.st.Log(out=io.StringIO()),
            **self.override(),
        )

    def main(self, *argv, **extra):
        return self.st.main(list(argv), home=self.home, **self.override(**extra))

    def versione(self, ctx, versione: str) -> Path:
        binario = ctx.paths.qdrant_version_dir(versione) / "qdrant.exe"
        binario.parent.mkdir(parents=True, exist_ok=True)
        binario.write_bytes(b"x")
        return binario

    def prepara(self, *, attiva: str | None = NUOVA, installate=(NUOVA,)):
        """An installed, aligned environment: venv with marker, Qdrant binaries, Qdrant config, user data."""
        ctx = self.ctx()
        home_mod.ensure_dirs(ctx.paths)
        self.crea_venv(ctx.paths.venv)
        s4 = self.st.S4Graphify()
        s4.check(ctx)
        s4.apply(ctx)
        for versione in installate:
            self.versione(ctx, versione)
        ctx.paths.qdrant_config.write_text(self.st.testo_config_qdrant(ctx.paths, self.st.PORTA_QDRANT), encoding="utf-8")
        ctx.paths.config.write_text("general:\n  language: it\n", encoding="utf-8")
        ctx.paths.projects.write_text('{"p": 1}\n', encoding="utf-8")
        ctx.paths.secrets.write_text("token: segreto\n", encoding="utf-8")
        (ctx.paths.qdrant_storage / "collection").mkdir(parents=True)
        (ctx.paths.qdrant_storage / "collection" / "dati.bin").write_bytes(b"dati")
        self.in_esecuzione = attiva
        self.eventi.clear()
        self.chiamate.clear()
        return ctx


@pytest.fixture
def amb(st, tmp_path, home, monkeypatch):
    return Amb(st, tmp_path, home, monkeypatch)


def impronta(home: Path) -> dict:
    """Name, mtime and size of every entry, except the log folder and the lock a setup run creates."""
    risultato = {}
    for p in sorted(home.rglob("*")):
        relativo = p.relative_to(home)
        if relativo.parts[0] in ("logs", "setup.lock"):
            continue
        s = p.stat()
        risultato[str(relativo)] = (s.st_mtime_ns, s.st_size if p.is_file() else -1)
    return risultato


def dati_utente(ctx) -> dict:
    voci = [ctx.paths.config, ctx.paths.projects, ctx.paths.secrets, ctx.paths.qdrant_storage / "collection" / "dati.bin"]
    return {str(p): p.read_bytes() for p in voci}


# --- --sync -----------------------------------------------------------------------


def test_sync_passi(st):
    assert [p.id for p in st.passi_per_modo("sync")] == ["S1", "S2", "S3", "S4", "S9", "S8"]
    assert st.passi_per_modo("sync")[4].dipende == ("S4",)


def test_sync_nulla_da_fare(amb, capsys):
    ctx = amb.prepara()
    prima = impronta(ctx.paths.home)
    assert amb.main("--sync") == 0
    assert "nulla da fare" in capsys.readouterr().out
    assert impronta(ctx.paths.home) == prima
    assert amb.eventi == []
    assert not any(c[0] in ("curl",) or c[:2] == ["uv", "sync"] for c in amb.chiamate)


def test_sync_non_esegue_ollama_ne_configurazione(amb, capsys):
    ctx = amb.prepara()
    ctx.paths.config.unlink()
    ctx.paths.projects.unlink()
    assert amb.main("--sync") == 0
    assert not ctx.paths.config.exists() and not ctx.paths.projects.exists()
    out = capsys.readouterr().out
    assert "[S6]" not in out and "[S7]" not in out


def test_sync_aggiorna_qdrant_con_snapshot(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    dati = dati_utente(ctx)
    assert amb.main("--sync") == 0
    assert amb.in_esecuzione == NUOVA
    assert not ctx.paths.qdrant_version_dir(VECCHIA).exists()
    assert (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()
    assert amb.eventi == ["snapshot kb_uno", "snapshot kb_due", "stop", f"start {NUOVA}"]
    assert dati_utente(ctx) == dati
    assert "versioni vecchie rimosse: 1.0.0" in capsys.readouterr().out


def test_sync_qdrant_rollback(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.fallisce_avvio = {NUOVA}
    dati = dati_utente(ctx)
    assert amb.main("--sync") == 1
    assert amb.in_esecuzione == VECCHIA  # the old binary runs again
    assert (ctx.paths.qdrant_version_dir(VECCHIA) / "qdrant.exe").is_file()
    assert not ctx.paths.qdrant_version_dir(NUOVA).exists()  # the new one is removed
    assert dati_utente(ctx) == dati
    out = capsys.readouterr().out
    assert "ripristinato Qdrant 1.0.0" in out and "non parte" in out and "snapshot" in out


def test_sync_rollback_ripristina_la_configurazione(amb):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    ctx.paths.qdrant_config.write_text("# configurazione precedente\n", encoding="utf-8")
    amb.fallisce_avvio = {NUOVA}
    assert amb.main("--sync") == 1
    assert ctx.paths.qdrant_config.read_text(encoding="utf-8") == "# configurazione precedente\n"


def test_sync_rollback_anche_il_vecchio_non_riparte(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.fallisce_avvio = {NUOVA, VECCHIA}
    assert amb.main("--sync") == 1
    assert amb.in_esecuzione is None
    assert (ctx.paths.qdrant_version_dir(VECCHIA) / "qdrant.exe").is_file()  # never deleted
    out = capsys.readouterr().out
    assert "anche il riavvio di Qdrant 1.0.0 è fallito" in out and "ripristinali dagli snapshot" in out


def test_sync_qdrant_era_fermo_resta_fermo_se_il_nuovo_non_parte(amb):
    ctx = amb.prepara(attiva=None, installate=(VECCHIA,))
    amb.fallisce_avvio = {NUOVA}
    assert amb.main("--sync") == 1
    assert amb.in_esecuzione is None
    assert f"start {VECCHIA}" not in amb.eventi
    assert (ctx.paths.qdrant_version_dir(VECCHIA) / "qdrant.exe").is_file()
    assert not ctx.paths.qdrant_version_dir(NUOVA).exists()


def test_sync_snapshot_fallito_non_tocca_qdrant(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.snapshot_ok = False
    assert amb.main("--sync") == 1
    assert amb.in_esecuzione == VECCHIA
    assert "stop" not in amb.eventi and f"start {NUOVA}" not in amb.eventi
    assert (ctx.paths.qdrant_version_dir(VECCHIA) / "qdrant.exe").is_file()
    assert "non è stato toccato" in capsys.readouterr().out


def test_sync_qdrant_che_non_si_ferma_non_avvia_il_nuovo(amb, capsys):
    amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.stop_inefficace = True
    assert amb.main("--sync") == 1
    assert f"start {NUOVA}" not in amb.eventi
    assert "non si è fermato" in capsys.readouterr().out


def test_sync_il_nuovo_risponde_con_un_altra_versione(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.avvia_come = {NUOVA: VECCHIA}
    assert amb.main("--sync") == 1
    assert "risponde Qdrant 1.0.0, atteso 2.0.0" in capsys.readouterr().out
    assert not ctx.paths.qdrant_version_dir(NUOVA).exists()
    assert amb.in_esecuzione == VECCHIA


def test_sync_download_fallito_non_tocca_qdrant(amb):
    amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.curl_codice = 7
    assert amb.main("--sync") == 1
    assert amb.in_esecuzione == VECCHIA
    assert amb.eventi == []  # not even the snapshot


def test_sync_pulisce_le_versioni_vecchie_dopo_un_sync_interrotto(amb):
    ctx = amb.prepara(attiva=NUOVA, installate=(VECCHIA, NUOVA))
    assert amb.main("--sync") == 0
    assert not ctx.paths.qdrant_version_dir(VECCHIA).exists()
    assert amb.in_esecuzione == NUOVA
    assert amb.eventi == []  # no restart, no snapshot


def test_sync_qdrant_attivo_ma_non_pronto(amb, capsys):
    amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    amb.pronto = False
    assert amb.main("--sync") == 1
    assert amb.eventi == []
    assert "non risponde" in capsys.readouterr().out


def test_sync_binario_della_versione_attiva_mancante(amb, capsys):
    amb.prepara(attiva=VECCHIA, installate=(NUOVA,))
    assert amb.main("--sync") == 1
    assert amb.eventi == []
    assert "non potrei ripristinarlo" in capsys.readouterr().out


def test_sync_senza_qdrant_installato(amb, capsys):
    amb.prepara(attiva=None, installate=())
    assert amb.main("--sync") == 1
    assert "esegui il setup senza --sync" in capsys.readouterr().out


def test_sync_qdrant_esterno_nulla_da_aggiornare(amb, capsys):
    ctx = amb.prepara(attiva=None, installate=())
    ctx.paths.config.write_text("infra:\n  qdrant:\n    managed: false\n    url: http://127.0.0.1:6999\n", encoding="utf-8")
    assert amb.main("--sync") == 0
    assert "Qdrant esterno: nulla da aggiornare" in capsys.readouterr().out


def test_sync_ambiente_non_aggiornato_non_tocca_qdrant(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    (amb.plugin / "uv.lock").write_text("lock-v2", encoding="utf-8")  # a new plugin version
    amb.sync_codice = 1
    assert amb.main("--sync") == 1
    assert amb.eventi == []  # S3 failed: S9 is skipped
    assert amb.in_esecuzione == VECCHIA
    out = capsys.readouterr().out
    assert "[S9] SALTATO" in out
    assert (ctx.paths.qdrant_version_dir(VECCHIA) / "qdrant.exe").is_file()


def test_sync_riallinea_il_venv_al_nuovo_lock(amb, st):
    ctx = amb.prepara()
    (amb.plugin / "uv.lock").write_text("lock-v2", encoding="utf-8")
    assert amb.main("--sync") == 0
    assert st.leggi_marcatore(ctx)["uv_lock_sha256"] == st.impronta_lock(amb.plugin)


# --- --repair ---------------------------------------------------------------------


def test_repair_passi(st):
    passi = st.passi_per_modo("repair")
    assert [p.id for p in passi] == ["S1", "S2", "R1", "S3", "S4", "R2", "S5", "S8"]
    per_id = {p.id: p for p in passi}
    assert "R1" in per_id["S3"].dipende and "R2" in per_id["S5"].dipende
    assert "R1" not in st.PASSI[2].dipende  # the shared tuple is untouched


def test_repair_ricrea_il_venv_e_conserva_configurazione_e_dati(amb, st):
    ctx = amb.prepara()
    (ctx.paths.venv / "residuo.txt").write_text("vecchio", encoding="utf-8")
    (ctx.paths.venv / "Scripts" / "graphify-mcp.exe").unlink()  # a broken environment
    dati = dati_utente(ctx)
    assert amb.main("--repair") == 0
    assert not (ctx.paths.venv / "residuo.txt").exists()
    assert (ctx.paths.venv / "Scripts" / "graphify-mcp.exe").is_file()
    assert st.leggi_marcatore(ctx) is not None
    assert dati_utente(ctx) == dati
    assert any(c[:2] == ["uv", "sync"] for c in amb.chiamate)


def test_repair_non_tocca_ollama_e_configurazione(amb, capsys):
    ctx = amb.prepara()
    ctx.paths.config.unlink()
    assert amb.main("--repair") == 0
    assert not ctx.paths.config.exists()
    out = capsys.readouterr().out
    assert "[S6]" not in out and "[S7]" not in out


def test_repair_binario_guasto_e_reinstallato(amb):
    ctx = amb.prepara(attiva=None)
    amb.binario_ok = False
    (ctx.paths.qdrant_version_dir(NUOVA) / "vecchio.txt").write_text("x", encoding="utf-8")
    originale = amb.run

    def run(cmd, env=None, **opzioni):
        if cmd[0] == "curl":
            amb.binario_ok = True  # the freshly downloaded binary is good
        return originale(cmd, env, **opzioni)

    assert amb.main("--repair", run=run) == 0
    assert not (ctx.paths.qdrant_version_dir(NUOVA) / "vecchio.txt").exists()
    assert (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()
    assert amb.in_esecuzione == NUOVA


def test_repair_binario_di_un_altra_versione_e_reinstallato(amb):
    ctx = amb.prepara(attiva=None)
    amb.versione_binario = "9.9.9"
    originale = amb.run

    def run(cmd, env=None, **opzioni):
        if cmd[0] == "curl":
            amb.versione_binario = None  # the freshly downloaded binary is the right one
        return originale(cmd, env, **opzioni)

    assert amb.main("--repair", run=run) == 0
    assert any(c[0] == "curl" for c in amb.chiamate)
    assert (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()


def test_repair_binario_sano_non_riscarica(amb):
    amb.prepara()
    assert amb.main("--repair") == 0
    assert not any(c[0] == "curl" for c in amb.chiamate)
    assert amb.eventi == []


def test_repair_binario_guasto_ma_in_uso(amb, capsys):
    ctx = amb.prepara()
    amb.binario_ok = False
    assert amb.main("--repair") == 1
    assert (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()  # kept
    assert amb.in_esecuzione == NUOVA
    assert "non lo tolgo" in capsys.readouterr().out


def test_repair_versione_diversa_rimanda_a_sync(amb, capsys):
    ctx = amb.prepara(attiva=VECCHIA, installate=(VECCHIA,))
    assert amb.main("--repair") == 1
    assert amb.eventi == []  # no restart onto the other version, no snapshot skipped
    assert amb.in_esecuzione == VECCHIA
    out = capsys.readouterr().out
    assert "setup.py --sync" in out
    assert not ctx.paths.qdrant_version_dir(NUOVA).exists()


def test_repair_venv_non_rimovibile(amb, st, monkeypatch, capsys):
    ctx = amb.prepara()
    originale = st.rimuovi
    monkeypatch.setattr(st, "rimuovi", lambda p: "file in uso" if p == ctx.paths.venv else originale(p))
    assert amb.main("--repair") == 1
    out = capsys.readouterr().out
    assert "[R1] ERRORE" in out and "[S3] SALTATO" in out
    assert not any(c[:2] == ["uv", "sync"] for c in amb.chiamate)
    assert not ctx.paths.venv_marker.exists()  # an interrupted repair must not look aligned


# --- --uninstall ------------------------------------------------------------------


def test_uninstall_conserva_dati(amb, capsys):
    ctx = amb.prepara(installate=(VECCHIA, NUOVA))
    (ctx.paths.qdrant / "qdrant-x.zip.123.part").write_bytes(b"p")
    (ctx.paths.qdrant / "2.0.0.tmp-123").mkdir()
    ctx.paths.qdrant_snapshots.mkdir(exist_ok=True)
    (ctx.paths.qdrant_snapshots / "s.snapshot").write_bytes(b"s")
    (ctx.paths.logs / "vecchio.log").write_text("log", encoding="utf-8")
    dati = dati_utente(ctx)
    assert amb.main("--uninstall", run=amb.run_vietato) == 0  # no uv, no command
    assert "stop" in amb.eventi and amb.in_esecuzione is None
    assert not ctx.paths.venv.exists()
    assert sorted(p.name for p in ctx.paths.qdrant.iterdir()) == ["config.yaml", "snapshots", "storage"]
    assert dati_utente(ctx) == dati
    assert (ctx.paths.qdrant_snapshots / "s.snapshot").is_file() and (ctx.paths.logs / "vecchio.log").is_file()
    out = capsys.readouterr().out
    assert "Conservati i dati" in out and "copilot plugin uninstall" in out
    assert not ctx.paths.setup_lock.exists()


def test_uninstall_ripetuto_non_fa_nulla(amb, capsys):
    amb.prepara()
    assert amb.main("--uninstall") == 0
    capsys.readouterr()
    assert amb.main("--uninstall") == 0
    assert "Nulla da rimuovere" in capsys.readouterr().out


def test_uninstall_senza_cartella_dati(amb, home, capsys):
    assert amb.main("--uninstall") == 0
    assert not home.exists()
    assert "Nulla da disinstallare" in capsys.readouterr().out


def test_uninstall_non_chiede_conferme_neanche_senza_terminale(amb):
    ctx = amb.prepara()
    amb.tty = False
    assert amb.main("--uninstall", "--yes") == 0
    assert amb.domande == []
    assert not ctx.paths.venv.exists()


def test_uninstall_qdrant_che_non_si_ferma_non_rimuove_nulla(amb, capsys):
    ctx = amb.prepara()
    amb.stop_errore = qdrant_ctl.QdrantCtlError("Qdrant (pid 77) non si ferma")
    assert amb.main("--uninstall") == 1
    assert ctx.paths.venv.is_dir() and (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()
    assert "Non è stato rimosso nulla" in capsys.readouterr().out
    assert not ctx.paths.setup_lock.exists()


def test_uninstall_qdrant_ancora_attivo_dopo_lo_stop(amb, capsys):
    ctx = amb.prepara()
    amb.stop_inefficace = True
    assert amb.main("--uninstall") == 1
    assert ctx.paths.venv.is_dir() and (ctx.paths.qdrant_version_dir(NUOVA) / "qdrant.exe").is_file()
    assert "ancora attivo" in capsys.readouterr().out


def test_uninstall_non_tocca_i_collegamenti_in_qdrant(amb, tmp_path):
    ctx = amb.prepara(attiva=None)
    esterno = tmp_path / "esterno"
    esterno.mkdir()
    (esterno / "prezioso.txt").write_text("non toccare", encoding="utf-8")
    link = ctx.paths.qdrant / "9.9.9"
    if not collega(link, esterno):
        pytest.skip("né symlink né junction possibili")
    assert amb.main("--uninstall") == 0
    assert os.path.lexists(link)
    assert (esterno / "prezioso.txt").read_text(encoding="utf-8") == "non toccare"


def test_rimuovi_un_collegamento_non_segue_la_destinazione(st, tmp_path):
    esterno = tmp_path / "esterno"
    esterno.mkdir()
    (esterno / "prezioso.txt").write_text("non toccare", encoding="utf-8")
    link = tmp_path / "link"
    if not collega(link, esterno):
        pytest.skip("né symlink né junction possibili")
    assert st.rimuovi(link) is None
    assert not os.path.lexists(link)
    assert (esterno / "prezioso.txt").read_text(encoding="utf-8") == "non toccare"


def test_uninstall_con_porta_occupata_da_altri_procede(amb):
    ctx = amb.prepara(attiva=None)
    amb.estraneo = True  # the venv and the binaries do not depend on that port
    assert amb.main("--uninstall") == 0
    assert not ctx.paths.venv.exists()


def test_uninstall_voce_non_rimovibile(amb, st, monkeypatch, capsys):
    ctx = amb.prepara()
    originale = st.rimuovi
    monkeypatch.setattr(st, "rimuovi", lambda p: "file in uso" if p == ctx.paths.venv else originale(p))
    assert amb.main("--uninstall") == 1
    assert "file in uso" in capsys.readouterr().out
    assert not (ctx.paths.qdrant_version_dir(NUOVA)).exists()  # the rest was removed anyway


# --- --uninstall --purge ----------------------------------------------------------


def test_purge_yes_non_basta_senza_terminale(amb, capsys):
    ctx = amb.prepara()
    amb.tty = False
    prima = impronta(ctx.paths.home)
    assert amb.main("--uninstall", "--purge", "--yes") == 1
    assert "Doppia conferma richiesta" in capsys.readouterr().out
    assert impronta(ctx.paths.home) == prima
    assert amb.eventi == []  # Qdrant is not even stopped


def test_purge_yes_non_salta_le_domande(amb, home):
    amb.prepara()
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge", "--yes") == 0
    assert len(amb.domande) == 2
    assert home.name in amb.domande[0]


def test_purge_cancella_tutto_e_lascia_il_resto(amb, home, tmp_path, capsys):
    ctx = amb.prepara()
    accanto = tmp_path / "accanto"
    accanto.mkdir()
    (accanto / "mio.txt").write_text("mio", encoding="utf-8")
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge", run=amb.run_vietato) == 0
    assert not home.exists()
    assert (accanto / "mio.txt").is_file()
    assert amb.in_esecuzione is None  # Qdrant was stopped first
    assert "Cancellata la cartella" in capsys.readouterr().out
    assert ctx.paths.setup_lock.exists() is False


@pytest.mark.parametrize(
    "risposte",
    [
        pytest.param(["altro nome"], id="nome-sbagliato"),
        pytest.param(["{nome}", "cancella"], id="seconda-conferma-sbagliata"),
        pytest.param(["{nome}", ""], id="seconda-vuota"),
        pytest.param([EOFError()], id="eof"),
        pytest.param(["{nome}", KeyboardInterrupt()], id="ctrl-c"),
    ],
)
def test_purge_annullato_non_cancella_nulla(amb, home, capsys, risposte):
    ctx = amb.prepara()
    prima = impronta(ctx.paths.home)
    amb.risposte = [r.format(nome=home.name) if isinstance(r, str) else r for r in risposte]
    assert amb.main("--uninstall", "--purge") == 1
    assert "Annullato" in capsys.readouterr().out
    assert impronta(ctx.paths.home) == prima
    assert amb.in_esecuzione == NUOVA and "stop" not in amb.eventi
    assert not ctx.paths.setup_lock.exists()


def test_purge_qdrant_che_non_si_ferma(amb, home, capsys):
    ctx = amb.prepara()
    prima = impronta(ctx.paths.home)
    amb.stop_errore = qdrant_ctl.QdrantCtlError("Qdrant (pid 77) non si ferma")
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 1
    assert "Non è stato cancellato nulla" in capsys.readouterr().out
    assert impronta(ctx.paths.home) == prima


def test_purge_ricontrolla_la_cartella_dopo_le_conferme(amb, home, capsys):
    ctx = amb.prepara()
    risposte = [home.name, "CANCELLA"]

    def chiedi(testo):
        amb.domande.append(testo)
        if len(amb.domande) == 2:  # while the user answers, the folder stops looking like a LIMET2 data folder
            for d in ctx.paths.directories():
                if d != home and d.exists():
                    shutil.rmtree(d)
        return risposte[len(amb.domande) - 1]

    assert amb.main("--uninstall", "--purge", chiedi=chiedi) == 1
    assert "Non è stato cancellato nulla" in capsys.readouterr().out
    assert ctx.paths.config.is_file()


def test_purge_porta_occupata_da_un_estraneo_non_cancella(amb, home, capsys):
    ctx = amb.prepara(attiva=None)
    prima = impronta(ctx.paths.home)
    amb.estraneo = True  # we cannot prove that the data are not in use
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 1
    assert "non riconosce" in capsys.readouterr().out
    assert impronta(ctx.paths.home) == prima


def test_purge_non_segue_i_collegamenti(amb, home, tmp_path):
    ctx = amb.prepara()
    esterno = tmp_path / "esterno"
    esterno.mkdir()
    (esterno / "prezioso.txt").write_text("non toccare", encoding="utf-8")
    if not collega(ctx.paths.cache / "link", esterno):
        pytest.skip("né symlink né junction possibili")
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 0
    assert not home.exists()
    assert (esterno / "prezioso.txt").read_text(encoding="utf-8") == "non toccare"


def test_purge_rifiuta_una_cartella_che_e_un_collegamento(amb, home, tmp_path, capsys):
    reale = tmp_path / "reale"
    reale.mkdir()
    (reale / "config.yaml").write_text("a: 1\n", encoding="utf-8")
    (reale / "qdrant").mkdir()
    if not collega(home, reale):
        pytest.skip("né symlink né junction possibili")
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 1
    assert "collegamento" in capsys.readouterr().out
    assert (reale / "config.yaml").is_file()


def test_purge_cancella_file_di_sola_lettura(amb, home):
    ctx = amb.prepara()
    sola_lettura = ctx.paths.cache / "ro.txt"
    sola_lettura.write_text("x", encoding="utf-8")
    os.chmod(sola_lettura, stat.S_IREAD)
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 0
    assert not home.exists()


def test_purge_il_lock_si_cancella_per_ultimo(amb, st, home, monkeypatch):
    ctx = amb.prepara()
    ordine: list[str] = []
    originale = st.rimuovi

    def spia(percorso):
        ordine.append(Path(percorso).name)
        return originale(percorso)

    monkeypatch.setattr(st, "rimuovi", spia)
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 0
    assert ordine[-1] == ctx.paths.setup_lock.name
    assert len(ordine) == len(set(ordine))


def test_purge_residui_non_cancellabili(amb, st, home, monkeypatch, capsys):
    ctx = amb.prepara()
    originale = st.rimuovi
    monkeypatch.setattr(st, "rimuovi", lambda p: "file in uso" if Path(p).name == "cache" else originale(p))
    amb.risposte = [home.name, "CANCELLA"]
    assert amb.main("--uninstall", "--purge") == 1
    out = capsys.readouterr().out
    assert "non tutto è stato cancellato" in out and "file in uso" in out
    assert home.is_dir() and (ctx.paths.cache).is_dir()
    assert not (ctx.paths.config).exists()  # what could be removed is gone


def test_purge_controlli_sulla_cartella(amb, st, home, tmp_path, monkeypatch):
    ctx = amb.prepara()
    assert st._controlla_purge(ctx) is None

    radice = amb.ctx()
    radice.paths = home_mod.paths(Path(tmp_path.anchor))
    assert "radice di un disco" in st._controlla_purge(radice)

    with monkeypatch.context() as m:
        m.setattr(Path, "home", classmethod(lambda cls: home))
        assert "cartella dell'utente" in st._controlla_purge(ctx)

    ctx.plugin_dir = home / "plugin"
    ctx.plugin_dir.mkdir()
    assert "contiene il plugin" in st._controlla_purge(ctx)


def test_purge_cartella_estranea(amb, st, tmp_path):
    estranea = tmp_path / "lavoro"
    estranea.mkdir()
    (estranea / "config.yaml").write_text("a: 1\n", encoding="utf-8")  # a config.yaml alone is not enough
    ctx = amb.ctx()
    ctx.paths = home_mod.paths(estranea)
    assert "non sembra una cartella dati" in st._controlla_purge(ctx)
    (estranea / "documenti").mkdir()
    assert "non sembra una cartella dati" in st._controlla_purge(ctx)
    (estranea / "qdrant").mkdir()
    assert st._controlla_purge(ctx) is None


def test_purge_senza_uninstall_e_un_errore_di_opzioni(st, capsys):
    with pytest.raises(SystemExit) as e:
        st.analizza(["--purge"])
    assert e.value.code == st.EXIT_OPZIONI
