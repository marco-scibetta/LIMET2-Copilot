"""Setup S5 (native Qdrant) and the minimal config reader tests (ST-07, DC-22; U29, I01)."""

import hashlib
import importlib.util
import io
import json
import os
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

from limet2 import config as config_mod
from limet2 import home as home_mod
from limet2 import qdrant_ctl

SETUP = Path(home_mod.PLUGIN_DIR) / "scripts" / "setup.py"
VERSIONE = "9.9.9"
ASSET_WIN = "qdrant-test-windows.zip"
ASSET_LINUX = "qdrant-test-linux.tar.gz"
UV_OK = "uv 0.9.5 (abcdef 2025-01-01)"


@pytest.fixture(scope="module")
def st():
    spec = importlib.util.spec_from_file_location("limet2_setup_qdrant_under_test", SETUP)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop(spec.name, None)


@pytest.fixture(autouse=True)
def senza_variabili(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith(("LIMET2_", "QDRANT__")):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "dati l2c è #1"  # spaces, non-ASCII, '#': all must survive in the Qdrant YAML


def zip_con(voci: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for nome, dati in voci.items():
            z.writestr(nome, dati)
    return buffer.getvalue()


def tar_con(voci: dict[str, bytes], *, symlink: str | None = None, hardlink: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as t:
        for nome, dati in voci.items():
            info = tarfile.TarInfo(nome)
            info.size = len(dati)
            t.addfile(info, io.BytesIO(dati))
        if symlink:
            info = tarfile.TarInfo(symlink)
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            t.addfile(info)
        if hardlink:  # a link the "data" filter accepts: only our own check rejects it
            info = tarfile.TarInfo(hardlink)
            info.type = tarfile.LNKTYPE
            info.linkname = next(iter(voci))
            t.addfile(info)
    return buffer.getvalue()


class Ambiente:
    """A fake plugin (``qdrant.lock``), a fake curl and a fake Qdrant controller."""

    def __init__(self, st, tmp_path, home, monkeypatch, *, payload=None, asset=ASSET_WIN, sistema="Windows", macchina="AMD64"):
        self.st, self.home, self.sistema, self.macchina = st, home, sistema, macchina
        self.payload = payload if payload is not None else zip_con({"qdrant.exe": b"MZ"})
        self.asset = asset
        self.plugin = tmp_path / "plugin"
        self.plugin.mkdir()
        self.scrivi_lock(self.payload)
        self.curl: list[list[str]] = []
        self.curl_opzioni: list[dict] = []
        self.curl_esito = (0, "")
        self.eventi: list[str] = []
        self.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.FERMO, "")
        self.start_errore: Exception | None = None
        self.avviato: list[tuple] = []
        monkeypatch.setattr(qdrant_ctl, "status", self._status)
        monkeypatch.setattr(qdrant_ctl, "start", self._start)
        monkeypatch.setattr(qdrant_ctl, "stop", self._stop)

    def scrivi_lock(self, archivio: bytes):
        chiave = "windows-x86_64" if self.asset.endswith(".zip") else "linux-x86_64"
        lock = {"version": VERSIONE, "assets": {chiave: {"name": self.asset, "sha256": hashlib.sha256(archivio).hexdigest()}}}
        (self.plugin / "qdrant.lock").write_text(json.dumps(lock), encoding="utf-8")

    def _status(self, qdir, url, managed=True):
        self.eventi.append("status")
        return self.stato

    def _start(self, qdir, binary, config, url, **extra):
        self.eventi.append("start")
        if self.start_errore:
            raise self.start_errore
        self.avviato.append((Path(binary), Path(config), url))
        self.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=4242, version=VERSIONE, ready=True)
        return self.stato

    def _stop(self, qdir, *args, **kwargs):
        self.eventi.append("stop")
        return True

    def run(self, cmd, env=None, **opzioni):
        if cmd[0] != "curl":
            raise AssertionError(f"comando inatteso: {cmd}")
        self.curl.append(list(cmd))
        self.curl_opzioni.append(opzioni)
        codice, errore = self.curl_esito
        if codice == 0:
            Path(cmd[cmd.index("-o") + 1]).write_bytes(self.payload)
        return self.st.Risultato(codice, "", errore)

    def ctx(self, **opzioni):
        ctx = self.st.Ctx(
            paths=home_mod.paths(self.home),
            opts=self.st.Opzioni(**opzioni),
            log=self.st.Log(),
            plugin_dir=self.plugin,
            run=self.run,
            port_free=lambda porta: True,
            system=self.sistema,
            machine=self.macchina,
        )
        ctx.paths.qdrant.mkdir(parents=True, exist_ok=True)
        return ctx

    def binario(self, ctx) -> Path:
        return ctx.paths.qdrant_version_dir(VERSIONE) / ("qdrant.exe" if self.sistema == "Windows" else "qdrant")


@pytest.fixture
def amb(st, tmp_path, home, monkeypatch):
    return Ambiente(st, tmp_path, home, monkeypatch)


def passo(st) -> object:
    return next(p for p in st.PASSI if p.id == "S5")


def installato(amb, ctx):
    """Bring the fake environment to 'installed, configured, running'."""
    binario = amb.binario(ctx)
    binario.parent.mkdir(parents=True)
    binario.write_bytes(b"x")
    ctx.paths.qdrant_config.write_text(amb.st.testo_config_qdrant(ctx.paths, amb.st.PORTA_QDRANT), encoding="utf-8")
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, f"http://127.0.0.1:{amb.st.PORTA_QDRANT}", pid=1, version=VERSIONE, ready=True)


def residui(ctx) -> list[str]:
    return sorted(p.name for p in ctx.paths.qdrant.iterdir() if p.name.endswith(".part") or ".tmp-" in p.name)


# --- S5 -----------------------------------------------------------------------


def test_s5_e_nei_passi_dopo_s2(st):
    s5 = passo(st)
    ids = [p.id for p in st.PASSI]
    assert s5.dipende == ("S2",) and ids.index("S5") == ids.index("S4") + 1


def test_installa_configura_e_avvia(st, amb):
    ctx = amb.ctx()
    assert passo(st).check(ctx).stato == st.DA_FARE
    esito = passo(st).apply(ctx)
    assert esito.stato == st.OK, esito
    assert amb.binario(ctx).read_bytes() == b"MZ"
    assert residui(ctx) == []
    (cmd,) = amb.curl
    assert cmd[-1] == f"{st.QDRANT_REPO_URL}/v{VERSIONE}/{ASSET_WIN}"
    assert cmd[cmd.index("--proto") + 1] == "=https" and cmd[cmd.index("--proto-redir") + 1] == "=https"
    assert amb.curl_opzioni[0]["timeout"] > st.TIMEOUT_DOWNLOAD
    assert amb.avviato == [(amb.binario(ctx), ctx.paths.qdrant_config, f"http://127.0.0.1:{st.PORTA_QDRANT}")]
    assert amb.eventi.count("stop") == 0


def test_config_qdrant_generata(st, amb):
    ctx = amb.ctx(qdrant_port=6555)
    assert passo(st).apply(ctx).stato == st.OK
    testo = ctx.paths.qdrant_config.read_text(encoding="utf-8")
    dati = yaml.safe_load(testo)
    assert dati["service"]["host"] == "127.0.0.1" and "0.0.0.0" not in testo
    assert dati["service"]["http_port"] == 6555 and dati["service"]["grpc_port"] is None
    assert dati["service"]["enable_cors"] is False and dati["telemetry_disabled"] is True
    assert "api_key" not in testo  # DEC-45
    assert Path(dati["storage"]["storage_path"]) == ctx.paths.qdrant_storage
    assert Path(dati["storage"]["snapshots_path"]) == ctx.paths.qdrant_snapshots
    assert amb.avviato[0][2] == "http://127.0.0.1:6555"


def test_hash_alterato_nessuna_estrazione(st, amb):
    amb.scrivi_lock(b"un altro contenuto")
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE
    assert any("hash non valido" in m for m in esito.messaggi)
    assert not ctx.paths.qdrant_version_dir(VERSIONE).exists()
    assert residui(ctx) == [] and amb.avviato == []


@pytest.mark.parametrize("nome", ["../fuori.txt", "/assoluto.txt", "C:/unita.txt", "a/../../fuori.txt"])
def test_zip_con_percorso_pericoloso(st, tmp_path, home, monkeypatch, nome):
    amb = Ambiente(st, tmp_path, home, monkeypatch, payload=zip_con({"qdrant.exe": b"MZ", nome: b"x"}))
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE and "estrazione" in esito.messaggi[0]
    assert not (tmp_path / "fuori.txt").exists() and not ctx.paths.qdrant_version_dir(VERSIONE).exists()
    assert residui(ctx) == [] and amb.avviato == []


def test_tar_posix_estrae_ed_e_eseguibile(st, tmp_path, home, monkeypatch):
    amb = Ambiente(
        st, tmp_path, home, monkeypatch, payload=tar_con({"qdrant": b"\x7fELF"}), asset=ASSET_LINUX, sistema="Linux", macchina="x86_64"
    )
    ctx = amb.ctx()
    assert passo(st).apply(ctx).stato == st.OK
    assert amb.binario(ctx).read_bytes() == b"\x7fELF"
    if os.name != "nt":
        assert amb.binario(ctx).stat().st_mode & 0o111 == 0o111


@pytest.mark.parametrize("difetto", ["traversal", "symlink", "hardlink"])
def test_tar_con_voci_pericolose(st, tmp_path, home, monkeypatch, difetto):
    payload = {
        "traversal": lambda: tar_con({"qdrant": b"x", "../fuori.txt": b"x"}),
        "symlink": lambda: tar_con({"qdrant": b"x"}, symlink="link"),
        "hardlink": lambda: tar_con({"qdrant": b"x"}, hardlink="copia"),
    }[difetto]()
    amb = Ambiente(st, tmp_path, home, monkeypatch, payload=payload, asset=ASSET_LINUX, sistema="Linux", macchina="x86_64")
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE
    assert not (tmp_path / "fuori.txt").exists() and not ctx.paths.qdrant_version_dir(VERSIONE).exists()
    assert residui(ctx) == []


def test_archivio_senza_il_binario(st, tmp_path, home, monkeypatch):
    amb = Ambiente(st, tmp_path, home, monkeypatch, payload=zip_con({"altro.txt": b"x"}))
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE and "qdrant.exe" in esito.messaggi[0]
    assert not ctx.paths.qdrant_version_dir(VERSIONE).exists() and residui(ctx) == []


def test_curl_mancante(st, amb):
    amb.curl_esito = (127, "")
    esito = passo(st).apply(amb.ctx())
    assert esito.stato == st.ERRORE and "curl non trovato" in esito.messaggi[0]
    assert any("infra.qdrant.managed: no" in r for r in esito.rimedi)
    assert amb.avviato == []


def test_download_fallito_mostra_stderr(st, amb):
    amb.curl_esito = (22, "curl: (22) The requested URL returned error: 404")
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE
    assert any("404" in m for m in esito.messaggi) and esito.rimedi
    assert not ctx.paths.qdrant_version_dir(VERSIONE).exists() and residui(ctx) == []


def test_residui_di_un_setup_interrotto_ripuliti(st, amb):
    ctx = amb.ctx()
    (ctx.paths.qdrant / "vecchio.zip.123.part").write_bytes(b"x")
    (ctx.paths.qdrant / f"{VERSIONE}.tmp-999").mkdir()
    (ctx.paths.qdrant / f"{VERSIONE}.tmp-999" / "qdrant.exe").write_bytes(b"x")
    ctx.paths.qdrant_storage.mkdir(parents=True)
    (ctx.paths.qdrant_storage / "dati").write_text("collezione", encoding="utf-8")
    assert passo(st).apply(ctx).stato == st.OK
    assert residui(ctx) == []
    assert (ctx.paths.qdrant_storage / "dati").read_text(encoding="utf-8") == "collezione"


def test_installazione_incompleta_viene_rifatta(st, amb):
    ctx = amb.ctx()
    cartella = ctx.paths.qdrant_version_dir(VERSIONE)
    cartella.mkdir(parents=True)
    (cartella / "resto.txt").write_text("senza binario", encoding="utf-8")
    assert passo(st).apply(ctx).stato == st.OK
    assert amb.binario(ctx).is_file() and not (cartella / "resto.txt").exists()


def test_secondo_avvio_nulla_da_fare(st, amb):
    ctx = amb.ctx()
    installato(amb, ctx)
    assert passo(st).check(ctx).stato == st.OK
    assert amb.curl == [] and amb.avviato == []


def test_riavvio_senza_download(st, amb):
    ctx = amb.ctx()
    installato(amb, ctx)
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.FERMO, "")
    prova = passo(st).check(ctx)
    assert prova.stato == st.DA_FARE and not any("scaricato" in m for m in prova.messaggi)
    assert passo(st).apply(ctx).stato == st.OK
    assert amb.curl == [] and len(amb.avviato) == 1


def test_versione_diversa_riavvia_prima_di_avviare(st, amb):
    ctx = amb.ctx()
    installato(amb, ctx)
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, "", pid=1, version="9.9.8", ready=True)
    assert passo(st).check(ctx).stato == st.DA_FARE
    amb.eventi.clear()
    assert passo(st).apply(ctx).stato == st.OK
    azioni = [e for e in amb.eventi if e != "status"]
    assert azioni == ["stop", "start"] and amb.curl == []


def test_config_cambiata_riavvia_dopo_lo_stop(st, amb):
    ctx = amb.ctx(qdrant_port=6444)
    installato(amb, ctx)  # config for the default port, the run wants 6444
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, "", pid=1, version=VERSIONE, ready=True)
    assert passo(st).check(ctx).stato == st.DA_FARE
    amb.eventi.clear()
    assert passo(st).apply(ctx).stato == st.OK
    assert [e for e in amb.eventi if e != "status"] == ["stop", "start"]
    assert yaml.safe_load(ctx.paths.qdrant_config.read_text(encoding="utf-8"))["service"]["http_port"] == 6444


def test_processo_estraneo_sulla_porta(st, amb):
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ESTRANEO, "", detail="altro")
    ctx = amb.ctx()
    for fase in (passo(st).check, passo(st).apply):
        esito = fase(ctx)
        assert esito.stato == st.ERRORE and "estraneo" in esito.messaggi[0]
    assert amb.curl == [] and amb.avviato == []


def test_avvio_fallito_indica_il_log(st, amb):
    amb.start_errore = qdrant_ctl.QdrantCtlError("Qdrant non risponde")
    ctx = amb.ctx()
    esito = passo(st).apply(ctx)
    assert esito.stato == st.ERRORE and "non risponde" in esito.messaggi[0]
    assert any("qdrant.log" in r for r in esito.rimedi)


def test_check_non_scrive_nulla(st, amb):
    ctx = amb.ctx()
    prima = sorted(p.name for p in ctx.paths.qdrant.rglob("*"))
    esito = passo(st).check(ctx)
    assert esito.stato == st.DA_FARE
    assert sorted(p.name for p in ctx.paths.qdrant.rglob("*")) == prima
    assert amb.curl == [] and amb.avviato == []


def test_qdrant_esterno_non_scarica_ne_avvia(st, amb):
    ctx = amb.ctx()
    ctx.paths.config.write_text(
        'infra:\n  qdrant:\n    managed: no\n    url: "http://127.0.0.1:7000"\n', encoding="utf-8"
    )
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.FERMO, "")
    for fase in (passo(st).check, passo(st).apply):
        esito = fase(ctx)
        assert esito.stato == st.ERRORE and "7000" in esito.messaggi[0] and esito.rimedi
    amb.stato = qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, "http://127.0.0.1:7000", ready=True)
    assert passo(st).apply(ctx).stato == st.OK
    assert amb.curl == [] and amb.avviato == [] and "stop" not in amb.eventi


def test_lock_senza_la_piattaforma(st, amb):
    (amb.plugin / "qdrant.lock").write_text('{"version": "1", "assets": {}}', encoding="utf-8")
    esito = passo(st).check(amb.ctx())
    assert esito.stato == st.ERRORE and "qdrant.lock" in esito.messaggi[0]


# --- minimal config reader (DC-22) ---------------------------------------------

CONFIG_A_MANO = {
    "managed_no": "infra:\n  qdrant:\n    managed: no\n    port: 6400\n",
    "managed_off_commento": "infra:\n  qdrant:\n    managed: off  # esterno\n",
    "managed_on": "infra:\n  qdrant:\n    managed: On\n    port: 6500\n",
    "url_citato_con_cancelletto": "infra:\n  qdrant:\n    managed: false\n    url: 'http://h:7001/x #y'\n",
    "porta_dashboard": "general:\n  dashboard:\n    port: 8800\n",
    "commenti_e_bom": "\ufeff# titolo\n\ninfra:\n  qdrant:  # qui\n    port: 6401\n",
    "altre_chiavi": "general:\n  language: it\ninfra:\n  qdrant:\n    port: 6402\n  altro: 1\n",
}


@pytest.mark.parametrize("nome", sorted(CONFIG_A_MANO))
def test_lettore_coincide_con_yaml(st, tmp_path, nome):
    percorso = tmp_path / "config.yaml"
    percorso.write_text(CONFIG_A_MANO[nome], encoding="utf-8")
    infra = st.leggi_infra(percorso, {})
    dati = yaml.safe_load(CONFIG_A_MANO[nome].lstrip("\ufeff"))
    qdrant = (dati.get("infra") or {}).get("qdrant") or {}
    assert infra.avvisi == () and infra.errori == ()
    assert infra.managed == qdrant.get("managed", True)
    assert infra.port_config == qdrant.get("port")
    assert infra.url_config == qdrant.get("url")
    assert infra.dashboard_port == ((dati.get("general") or {}).get("dashboard") or {}).get("port", st.PORTA_DASHBOARD)


def test_lettore_su_file_scritto_da_config(st, tmp_path):
    cartella = tmp_path / "h"
    config_mod.write_defaults(cartella, qdrant_port=6611)
    infra = st.leggi_infra(home_mod.paths(cartella).config, {})
    effettivo = config_mod.load(cartella)
    assert infra.avvisi == () and infra.managed is effettivo["infra.qdrant.managed"]
    assert infra.porta(None) == effettivo["infra.qdrant.port"] == 6611
    assert infra.dashboard_port == effettivo["general.dashboard.port"]
    config_mod.save(cartella, {**effettivo.values, "infra.qdrant.managed": False, "infra.qdrant.url": "http://10.0.0.5:6333"})
    esterno = st.leggi_infra(home_mod.paths(cartella).config, {})
    assert esterno.managed is False and esterno.url(None) == "http://10.0.0.5:6333"


def test_file_assente_usa_i_predefiniti(st, tmp_path):
    infra = st.leggi_infra(tmp_path / "manca.yaml", {})
    assert (infra.managed, infra.porta(None), infra.dashboard_port, infra.avvisi) == (
        True, st.PORTA_QDRANT, st.PORTA_DASHBOARD, ()
    )  # fmt: skip


@pytest.mark.parametrize(
    "testo",
    [
        "infra:\n\tqdrant:\n\t\tport: 6401\n",
        "infra:\n  qdrant:\n    port: 6401\n    port: 6402\n",
        "infra: {qdrant: {port: 6401}}\n",
        "infra:\n  qdrant: [port, 6401]\n",
        "- infra\n- qdrant\n",
    ],
    ids=["tab", "duplicata", "flow", "sequenza", "radice_lista"],
)
def test_lettore_ignora_il_file_ambiguo(st, tmp_path, testo):
    percorso = tmp_path / "config.yaml"
    percorso.write_text(testo, encoding="utf-8")
    infra = st.leggi_infra(percorso, {})
    assert infra.port_config is None and infra.managed is True
    assert len(infra.avvisi) == 1 and "config.yaml" in infra.avvisi[0]


def test_valore_non_valido_nel_file_e_un_avviso(st, tmp_path):
    percorso = tmp_path / "config.yaml"
    percorso.write_text("infra:\n  qdrant:\n    port: 80\n    managed: forse\n", encoding="utf-8")
    infra = st.leggi_infra(percorso, {})
    assert infra.port_config is None and infra.managed is True and len(infra.avvisi) == 2


def test_variabile_ha_la_precedenza_sul_file(st, tmp_path):
    percorso = tmp_path / "config.yaml"
    percorso.write_text("infra:\n  qdrant:\n    managed: yes\n    port: 6401\n", encoding="utf-8")
    infra = st.leggi_infra(percorso, {"LIMET2_INFRA__QDRANT__PORT": "6999", "LIMET2_INFRA__QDRANT__MANAGED": "0"})
    assert infra.port_config == 6999 and infra.managed is False and infra.errori == ()


@pytest.mark.parametrize(
    "nome, valore",
    [("LIMET2_INFRA__QDRANT__PORT", "80"), ("LIMET2_INFRA__QDRANT__PORT", "abc"), ("LIMET2_INFRA__QDRANT__MANAGED", "forse")],
)
def test_variabile_non_valida_e_un_errore(st, tmp_path, nome, valore):
    infra = st.leggi_infra(tmp_path / "manca.yaml", {nome: valore})
    assert len(infra.errori) == 1 and nome in infra.errori[0]


# --- S1 with the new settings ---------------------------------------------------


def run_prerequisiti(st):
    def run(cmd, env=None, **opzioni):
        if cmd[0] == "uv":
            return st.Risultato(0, UV_OK, "")
        return st.Risultato(0, "1.0", "")

    return run


def s1(st, home, argv=(), *, config=None, occupate=(), **extra):
    if config is not None:
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.yaml").write_text(config, encoding="utf-8")
    parametri = dict(
        run=run_prerequisiti(st), port_free=lambda p: p not in occupate, pid_alive=lambda p: False, system="Windows", machine="AMD64"
    )
    parametri.update(extra)
    ctx = st.Ctx(paths=home_mod.paths(home), opts=st.analizza(list(argv)), log=st.Log(), **parametri)
    return st.S1Prerequisiti().check(ctx)


def test_s1_arm_con_qdrant_esterno_passa(st, home):
    esito = s1(st, home, config="infra:\n  qdrant:\n    managed: no\n    url: http://h:6333\n", machine="ARM64")
    assert esito.stato == st.OK


def test_s1_arm_senza_config_si_ferma(st, home):
    esito = s1(st, home, machine="ARM64")
    assert esito.stato == st.ERRORE and any("windows-aarch64" in m for m in esito.messaggi)


def test_s1_qdrant_esterno_ignora_la_porta_occupata(st, home):
    esito = s1(st, home, config="infra:\n  qdrant:\n    managed: no\n    url: http://h:6333\n", occupate=(st.PORTA_QDRANT,))
    assert esito.stato == st.OK


def test_s1_porta_qdrant_uguale_alla_dashboard(st, home):
    esito = s1(st, home, ["--qdrant-port", str(st.PORTA_DASHBOARD)])
    assert esito.stato == st.ERRORE and any("dashboard" in m for m in esito.messaggi)


def test_s1_porta_della_dashboard_letta_dal_file(st, home):
    config = "general:\n  dashboard:\n    port: 8800\n"
    assert s1(st, home, config=config, occupate=(8800,)).stato == st.ERRORE
    assert s1(st, home, config=config, occupate=(st.PORTA_DASHBOARD,)).stato == st.OK


def test_s1_opzione_diversa_dalla_config(st, home):
    esito = s1(st, home, ["--qdrant-port", "6600"], config="infra:\n  qdrant:\n    port: 6401\n")
    assert esito.stato == st.ERRORE and any("diverge" in m for m in esito.messaggi)


def test_s1_variabile_non_valida_blocca(st, home, monkeypatch):
    monkeypatch.setenv("LIMET2_INFRA__QDRANT__PORT", "abc")
    esito = s1(st, home)
    assert esito.stato == st.ERRORE and any("LIMET2_INFRA__QDRANT__PORT" in m for m in esito.messaggi)
