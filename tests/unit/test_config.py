"""Configuration tests (CD-03, CD-04; RF-40; BUG-24, BUG-25, BUG-36)."""

import ast
import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import config as cfg
from limet2 import home as h

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "plugins" / "limet2-copilot" / "lib"
FIXTURES = REPO / "tests" / "fixtures" / "config"

# Hand-written from FUNZ section 5.5 (CFG-01, CFG-02, CFG-06): the global keys.
CHIAVI_ATTESE = {
    "general.display_name",
    "general.language",
    "general.command_target",
    "general.shell",
    "general.dashboard.port",
    "general.dashboard.open_browser",
    "general.playground",
    "infra.qdrant.managed",
    "infra.qdrant.port",
    "infra.qdrant.autostart",
    "infra.qdrant.url",
    "infra.ollama.url",
    "infra.ollama.model",
    "infra.ollama.dim",
    "cerebro.embedding.document_prefix",
    "cerebro.embedding.query_prefix",
    "cerebro.ollama.keep_alive",
    "cerebro.reindex.confirm_minutes",
    "hooks.reminder",
    "hooks.intent",
    "hooks.changelog",
}


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch, tmp_path):
    for name in list(os.environ):
        if name.startswith("LIMET2_"):
            monkeypatch.delenv(name)
    for name in ("QDRANT_URL", "OLLAMA_URL", "PROJECT", "EMBEDDING_MODEL", "EMBEDDING_DIM"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def home(tmp_path) -> Path:
    cartella = tmp_path / "dati l2c è"  # spaces and a non-ASCII character (TST-22)
    cartella.mkdir()
    return cartella


def metti_config(home: Path, fixture: str) -> Path:
    destinazione = home / "config.yaml"
    shutil.copyfile(FIXTURES / fixture, destinazione)
    return destinazione


def test_default_cfg(home):
    c = cfg.load(home)
    assert c.values == {
        "general.display_name": getpass.getuser(),
        "general.language": "it",
        "general.command_target": "copilot-cli",
        "general.shell": "auto",
        "general.dashboard.port": 8787,
        "general.dashboard.open_browser": True,
        "general.playground": False,
        "infra.qdrant.managed": True,
        "infra.qdrant.port": 6433,
        "infra.qdrant.autostart": False,
        "infra.qdrant.url": "http://127.0.0.1:6433",
        "infra.ollama.url": "http://127.0.0.1:11434",
        "infra.ollama.model": "embeddinggemma",
        "infra.ollama.dim": 768,
        "cerebro.embedding.document_prefix": "title: none | text: ",
        "cerebro.embedding.query_prefix": "task: search result | query: ",
        "cerebro.ollama.keep_alive": "30m",
        "cerebro.reindex.confirm_minutes": 10,
        "hooks.reminder": True,
        "hooks.intent": True,
        "hooks.changelog": True,
    }


def test_precedenza_default_file_env(monkeypatch, home):
    (home / "config.yaml").write_text("infra:\n  qdrant:\n    port: 6500\n", encoding="utf-8")
    assert cfg.load(home)["infra.qdrant.port"] == 6500
    monkeypatch.setenv("LIMET2_INFRA__QDRANT__PORT", "6600")
    c = cfg.load(home)
    assert c["infra.qdrant.port"] == 6600
    assert c.origins["infra.qdrant.port"] == "env"


def test_origine_valori(monkeypatch, home):
    metti_config(home, "valido.yaml")
    monkeypatch.setenv("LIMET2_HOOKS__INTENT", "no")
    c = cfg.load(home)
    assert c.origins["general.language"] == "file"
    assert c.origins["hooks.reminder"] == "file"
    assert c.origins["hooks.intent"] == "env"
    assert c["hooks.intent"] is False
    assert c.origins["hooks.changelog"] == "default"
    assert set(c.origins) == CHIAVI_ATTESE


def test_env_non_valida_nomina_la_variabile(monkeypatch, home):
    monkeypatch.setenv("LIMET2_GENERAL__DASHBOARD__PORT", "abc")
    with pytest.raises(cfg.ValidationError, match="LIMET2_GENERAL__DASHBOARD__PORT"):
        cfg.load(home)
    monkeypatch.setenv("LIMET2_GENERAL__DASHBOARD__PORT", "80")
    with pytest.raises(cfg.ValidationError, match="1024 e 65535"):
        cfg.load(home)


def test_file_vuoto_usa_i_default(home):
    (home / "config.yaml").write_text("", encoding="utf-8")
    assert cfg.load(home).origins["general.language"] == "default"


def test_bug_36_variabili_generiche_ignorate(monkeypatch, tmp_path, home):
    monkeypatch.setenv("QDRANT_URL", "http://altro:1")
    monkeypatch.setenv("OLLAMA_URL", "http://altro:2")
    monkeypatch.setenv("PROJECT", "intruso")
    monkeypatch.setenv("EMBEDDING_MODEL", "altro-modello")
    (tmp_path / ".env").write_text("LIMET2_INFRA__QDRANT__PORT=7000\nQDRANT_URL=http://altro:3\n", encoding="utf-8")
    c = cfg.load(home)
    assert c["infra.qdrant.url"] == "http://127.0.0.1:6433"
    assert c["infra.ollama.url"] == "http://127.0.0.1:11434"
    assert c["infra.ollama.model"] == "embeddinggemma"
    assert c["infra.qdrant.port"] == 6433
    assert set(c.origins.values()) == {"default"}


def test_bug_24_infra_globale(home):
    # The first project of the registry carries its own infra: the global config must not follow it.
    (home / "projects.json").write_text(
        '{"primo": {"name": "Primo", "root": "C:\\\\x", "infra": {"qdrant": {"url": "http://10.9.9.9:1"}}}}',
        encoding="utf-8",
    )
    assert cfg.load(home)["infra.qdrant.url"] == "http://127.0.0.1:6433"


def test_bug_25_yaml_malformato_con_riga(home):
    metti_config(home, "malformato_riga4.yaml")
    with pytest.raises(cfg.ConfigError, match=r"config\.yaml:4"):
        cfg.load(home)


def test_radice_non_mappa_rifiutata(home):
    (home / "config.yaml").write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(cfg.ConfigError, match=r"config\.yaml:1"):
        cfg.load(home)


def test_chiave_sconosciuta_rifiutata(home):
    metti_config(home, "chiave_sconosciuta.yaml")
    with pytest.raises(cfg.ValidationError) as e:
        cfg.load(home)
    assert e.value.key == "infra.qdrant.prot"
    assert "config.yaml:5" in str(e.value)


@pytest.mark.parametrize(
    ("testo", "chiave"),
    [
        ("general:\n  dashboard:\n    port: '8787'\n", "general.dashboard.port"),
        ("general:\n  dashboard:\n    port: true\n", "general.dashboard.port"),
        ("hooks:\n  reminder: 'no'\n", "hooks.reminder"),
        ("general:\n  language: fr\n", "general.language"),
        ("infra:\n  qdrant:\n    url: ftp://x\n", "infra.qdrant.url"),
        ("cerebro:\n  ollama:\n    keep_alive: presto\n", "cerebro.ollama.keep_alive"),
        ("infra:\n  ollama:\n    dim: 0\n", "infra.ollama.dim"),
        ("general:\n  dashboard: 5\n", "general.dashboard"),
    ],
)
def test_valori_non_validi_rifiutati(home, testo, chiave):
    (home / "config.yaml").write_text(testo, encoding="utf-8")
    with pytest.raises(cfg.ValidationError) as e:
        cfg.load(home)
    assert e.value.key == chiave


def test_chiavi_lette_uguali_schema(home):
    assert set(cfg.load(home).values) == CHIAVI_ATTESE
    assert set(cfg.SCHEMA) == CHIAVI_ATTESE
    nomi_env = [cfg.env_name(k) for k in CHIAVI_ATTESE]
    assert len(set(nomi_env)) == len(CHIAVI_ATTESE)
    assert cfg.env_name("infra.qdrant.url") == "LIMET2_INFRA__QDRANT__URL"
    assert cfg.env_name("general.dashboard.open_browser") == "LIMET2_GENERAL__DASHBOARD__OPEN_BROWSER"

    # Every global key written as a string in the library must exist in the schema.
    prefissi = ("general.", "infra.", "cerebro.", "hooks.")
    usate = set()
    for sorgente in (LIB / "limet2").glob("*.py"):
        if sorgente.name == "config_schema.py":
            continue
        for nodo in ast.walk(ast.parse(sorgente.read_text(encoding="utf-8"))):
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and nodo.value.startswith(prefissi):
                if " " not in nodo.value and not nodo.value.endswith("."):
                    usate.add(nodo.value)
    assert usate <= CHIAVI_ATTESE, usate - CHIAVI_ATTESE


def test_default_127_0_0_1(home):
    urls = {k: v for k, v in cfg.load(home).values.items() if isinstance(v, str) and v.startswith("http")}
    assert urls == {
        "infra.qdrant.url": "http://127.0.0.1:6433",
        "infra.ollama.url": "http://127.0.0.1:11434",
    }
    assert "localhost" not in cfg.load(home).values["infra.qdrant.url"]


def test_salvataggio_valido_crea_file_e_backup(home):
    assert cfg.save(home, {"infra.qdrant.port": 6500}) is None  # nothing to back up the first time
    prima = (home / "config.yaml").read_bytes()
    backup = cfg.save(home, {"infra.qdrant.port": 6501})
    assert backup is not None and backup.read_bytes() == prima
    assert cfg.load(home)["infra.qdrant.port"] == 6501
    assert cfg.load(home).origins["infra.qdrant.port"] == "file"


def test_salvataggio_non_valido_non_scrive(home):
    cfg.save(home, {"infra.qdrant.port": 6500})
    prima = (home / "config.yaml").read_bytes()
    backup_prima = cfg.list_backups(home)
    with pytest.raises(cfg.ValidationError) as e:
        cfg.save(home, {"general.dashboard.port": 80})
    assert e.value.key == "general.dashboard.port"
    assert "1024 e 65535" in e.value.rule
    assert (home / "config.yaml").read_bytes() == prima
    assert cfg.list_backups(home) == backup_prima
    with pytest.raises(cfg.ValidationError):
        cfg.save(home, {"chiave.inventata": 1})
    assert (home / "config.yaml").read_bytes() == prima


def test_scrittura_atomica_interrotta(monkeypatch, home):
    cfg.save(home, {"infra.qdrant.port": 6500})
    prima = (home / "config.yaml").read_bytes()

    def rename_fallita(*args, **kwargs):
        raise OSError("disco pieno simulato")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", rename_fallita)
        with pytest.raises(OSError, match="disco pieno"):
            cfg.save(home, {"infra.qdrant.port": 6700})
    assert (home / "config.yaml").read_bytes() == prima
    assert sorted(f.name for f in home.iterdir() if f.is_file()) == ["config.yaml"]


def test_backup_ultimi_10(home):
    for porta in range(6500, 6512):  # 12 saves: 11 backups of the previous states
        cfg.save(home, {"infra.qdrant.port": porta})
    backups = cfg.list_backups(home)
    assert len(backups) == 10
    porte = [cfg._read_file(b)[0]["infra.qdrant.port"] for b in backups]
    assert porte == list(range(6501, 6511))  # the oldest state (6500) is gone, oldest first


def test_diff_anteprima(home):
    vecchio = {"infra.qdrant.port": 6433, "hooks.reminder": True, "general.language": "it"}
    nuovo = {"infra.qdrant.port": 6500, "hooks.reminder": True, "general.shell": "bash"}
    assert [str(c) for c in cfg.diff(vecchio, nuovo)] == [
        'general.language: "it" → (assente)',
        'general.shell: (assente) → "bash"',
        "infra.qdrant.port: 6433 → 6500",
    ]
    assert cfg.diff(vecchio, vecchio) == []


def test_restore_backup(home):
    cfg.save(home, {"infra.qdrant.port": 6500, "general.language": "en"})
    cfg.save(home, {"infra.qdrant.port": 6600})
    (backup,) = cfg.list_backups(home)
    cfg.restore(home, backup)
    c = cfg.load(home)
    assert (c["infra.qdrant.port"], c["general.language"]) == (6500, "en")
    assert len(cfg.list_backups(home)) == 2  # restore backs up the state it replaces


def test_restore_rifiuta_file_fuori_dai_backup_e_backup_corrotti(home, tmp_path):
    cfg.save(home, {"infra.qdrant.port": 6500})
    estraneo = tmp_path / "config-estraneo.yaml"
    estraneo.write_text("infra:\n  qdrant:\n    port: 6900\n", encoding="utf-8")
    with pytest.raises(cfg.ConfigError, match="deve stare in"):
        cfg.restore(home, estraneo)
    with pytest.raises(cfg.ConfigError, match="inesistente"):
        cfg.restore(home, "config-19990101-000000.yaml")
    (home / "backups").mkdir(exist_ok=True)
    (home / "backups" / "config-20000101-000000.yaml").write_text("general:\n  language: xx\n", encoding="utf-8")
    prima = (home / "config.yaml").read_bytes()
    with pytest.raises(cfg.ValidationError):
        cfg.restore(home, "config-20000101-000000.yaml")
    assert (home / "config.yaml").read_bytes() == prima


def test_write_defaults_amb02(home, capsys):
    argv = ["write-defaults", "--home", str(home), "--qdrant-managed", "no", "--qdrant-url", "http://localhost:6333"]
    assert cfg.main(argv) == 0
    c = cfg.load(home)
    assert c["infra.qdrant.managed"] is False
    assert c["infra.qdrant.url"] == "http://localhost:6333"
    assert c["infra.ollama.model"] == "embeddinggemma"
    assert set(c.origins.values()) == {"file"}


def test_write_defaults_non_sovrascrive(home, capsys):
    (home / "config.yaml").write_text("general:\n  language: en\n", encoding="utf-8")
    prima = (home / "config.yaml").read_bytes()
    assert cfg.main(["write-defaults", "--home", str(home), "--qdrant-port", "6700"]) == 0
    assert (home / "config.yaml").read_bytes() == prima
    assert "non modificato" in capsys.readouterr().out


def test_write_defaults_porta_aggiorna_url(home):
    assert cfg.main(["write-defaults", "--home", str(home), "--qdrant-port", "6700"]) == 0
    c = cfg.load(home)
    assert (c["infra.qdrant.port"], c["infra.qdrant.url"]) == (6700, "http://127.0.0.1:6700")


@pytest.mark.parametrize(
    "extra",
    [["--qdrant-managed", "no"], ["--qdrant-port", "80"], ["--qdrant-url", "non-un-url"]],
)
def test_write_defaults_errori_senza_file(home, capsys, extra):
    assert cfg.main(["write-defaults", "--home", str(home), *extra]) == 2
    assert "errore:" in capsys.readouterr().err
    assert not (home / "config.yaml").exists()


def test_write_defaults_si_ferma_se_malformato(home, capsys):
    destinazione = metti_config(home, "malformato_riga4.yaml")
    prima = destinazione.read_bytes()
    assert cfg.main(["write-defaults", "--home", str(home)]) == 2
    assert "config.yaml:4" in capsys.readouterr().err
    assert destinazione.read_bytes() == prima


def test_cli_home_relativa_rifiutata(capsys):
    assert cfg.main(["show", "--home", "dati"]) == 2
    assert "assoluto" in capsys.readouterr().err


def test_show_senza_segreti_con_origine(monkeypatch, home, capsys):
    metti_config(home, "valido.yaml")
    monkeypatch.setenv("LIMET2_DB__PASSWORD", "L2C-SEGRETO-0001")
    assert cfg.main(["show", "--home", str(home)]) == 0
    righe = capsys.readouterr().out.splitlines()
    assert "infra.qdrant.port = 6500  [file]" in righe
    assert "infra.qdrant.managed = true  [default]" in righe
    assert len(righe) == len(CHIAVI_ATTESE)
    assert not any("SEGRETO" in r or "password" in r for r in righe)


def test_cli_come_modulo(home):
    env = {**os.environ, "PYTHONPATH": str(LIB), "PYTHONDONTWRITEBYTECODE": "1"}
    esito = subprocess.run(
        [sys.executable, "-m", "limet2.config", "write-defaults", "--home", str(home)],
        capture_output=True, text=True, env=env, check=False,
    )
    assert esito.returncode == 0, esito.stderr
    assert (home / "config.yaml").is_file()
    assert h.paths(home).config == home / "config.yaml"
