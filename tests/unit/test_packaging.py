"""Repository packaging tests (TST-13). T01: .gitignore and tree; T16 adds the rest."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
CATALOGO = RADICE / ".github" / "plugin" / "marketplace.json"
MANIFEST = RADICE / "plugins" / "limet2-copilot" / "plugin.json"
SCHEMA = RADICE / "tests" / "fixtures" / "schemas" / "plugin.schema.json"

# Entries created by T01 (SPEC RM-01, DESIGN §2.1). Each later task adds its own.
CARTELLE = [
    ".github/plugin",
    ".github/workflows",
    "plugins/limet2-copilot/scripts",
    "plugins/limet2-copilot/lib/limet2",
    "tools",
    "tests/unit",
    "tests/integration",
    "tests/fixtures",
    "docs-limet/analisi",
]
FILE = [
    ".gitignore",
    "README.md",
    "INSTALL.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    ".github/plugin/marketplace.json",
    "plugins/limet2-copilot/plugin.json",
    "tests/fixtures/schemas/plugin.schema.json",
    "plugins/limet2-copilot/pyproject.toml",
    "plugins/limet2-copilot/uv.lock",
    "plugins/limet2-copilot/qdrant.lock",
    "tools/update_qdrant_lock.py",
    "plugins/limet2-copilot/lib/limet2/__init__.py",
    "plugins/limet2-copilot/lib/limet2/home.py",
    "plugins/limet2-copilot/lib/limet2/fsutil.py",
    "plugins/limet2-copilot/lib/limet2/config_schema.py",
    "plugins/limet2-copilot/lib/limet2/config.py",
    "plugins/limet2-copilot/lib/limet2/registry.py",
    "plugins/limet2-copilot/lib/limet2/secrets.py",
    "tests/unit/test_secrets.py",
    "plugins/limet2-copilot/lib/limet2/qdrant_ctl.py",
    "tests/unit/test_qdrant_ctl.py",
    "plugins/limet2-copilot/scripts/setup.py",
    "tests/unit/test_setup_base.py",
    "tests/unit/test_setup_venv.py",
    "tests/amb02.py",
    "tests/conftest.py",
    "tests/fixtures/fake_ollama.py",
    "tests/integration/test_amb02_protezione.py",
    "tests/unit/test_fake_ollama.py",
    "pytest.ini",
]

IGNORATI = [
    ".dev-home/config.yaml",
    ".venv/bin/python",
    "node_modules/x/index.js",
    "tests/.work/run/x.txt",
]
NON_IGNORATI = [
    "dashboard/dist/index.html",
    "docs/html/index.html",
    "plugins/limet2-copilot/uv.lock",
]


def _check_ignore(percorso: str) -> bool:
    r = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", percorso],
        cwd=RADICE,
        capture_output=True,
    )
    if r.returncode not in (0, 1):
        pytest.fail(f"git check-ignore ha fallito: {r.stderr.decode(errors='replace')}")
    return r.returncode == 0


@pytest.mark.skipif(shutil.which("git") is None, reason="git non disponibile")
def test_gitignore_regole():
    for p in IGNORATI:
        assert _check_ignore(p), f"{p} deve essere ignorato"
    for p in NON_IGNORATI:
        assert not _check_ignore(p), f"{p} non deve essere ignorato"

    righe = (RADICE / ".gitignore").read_text(encoding="utf-8").splitlines()
    for n, riga in enumerate(righe, start=1):
        voce = riga.strip()
        if not voce or voce.startswith("#"):
            continue
        assert "dist" not in voce, f".gitignore:{n}: '{voce}' ignora dist (A8)"
        assert "html" not in voce, f".gitignore:{n}: '{voce}' ignora html (A8)"


def test_albero_repository():
    mancanti = [c for c in CARTELLE if not (RADICE / c).is_dir()]
    mancanti += [f for f in FILE if not (RADICE / f).is_file()]
    assert not mancanti, f"mancano: {', '.join(mancanti)}"


def _json(percorso: Path) -> dict:
    return json.loads(percorso.read_text(encoding="utf-8"))


def test_marketplace_campi():
    cat = _json(CATALOGO)
    assert cat.get("name") == "limet2-marketplace"
    assert cat.get("owner", {}).get("name"), "owner.name mancante"
    meta = cat.get("metadata", {})
    assert meta.get("description"), "metadata.description mancante"
    assert meta.get("version"), "metadata.version mancante"

    assert len(cat.get("plugins", [])) == 1, "il catalogo deve avere un solo plugin"
    voce = cat["plugins"][0]
    assert voce.get("name") == "limet2-copilot"
    assert voce.get("description"), "plugins[0].description mancante"
    assert voce.get("version"), "plugins[0].version mancante"
    assert voce.get("source") == "./plugins/limet2-copilot"
    for testo in (meta["description"], voce["description"]):
        assert "claude" not in testo.lower(), "RF-33: nessun riferimento a Claude"


def test_marketplace_source_relativo():
    for voce in _json(CATALOGO)["plugins"]:
        source = voce["source"]
        assert source.startswith("./plugins/"), f"{voce['name']}: source '{source}' fuori da ./plugins/"
        assert ".." not in source.split("/"), f"{voce['name']}: source '{source}' risale di cartella"
        assert (RADICE / source).is_dir(), f"{voce['name']}: la cartella '{source}' non esiste"


def test_versioni_coerenti():
    import tomllib

    from limet2 import __version__

    cat = _json(CATALOGO)
    pyproject = tomllib.loads((RADICE / "plugins/limet2-copilot/pyproject.toml").read_text(encoding="utf-8"))
    versioni = {
        "plugin.json": _json(MANIFEST)["version"],
        "marketplace metadata": cat["metadata"]["version"],
        "marketplace plugins[0]": cat["plugins"][0]["version"],
        "pyproject.toml": pyproject["project"]["version"],
        "limet2.__version__": __version__,
    }
    assert len(set(versioni.values())) == 1, f"versioni diverse: {versioni}"


def test_plugin_json_schema():
    from jsonschema import Draft202012Validator

    validatore = Draft202012Validator(_json(SCHEMA))
    manifest = _json(MANIFEST)
    errori = [e.message for e in validatore.iter_errors(manifest)]
    assert not errori, f"plugin.json non valido: {errori}"

    # The validator must actually reject invalid cases (RM-03).
    con_icon = {**manifest, "icon": "x.png"}
    assert any("icon" in e.message for e in validatore.iter_errors(con_icon))
    nome_errato = {**manifest, "name": "LIMET2--Copilot"}
    assert list(validatore.iter_errors(nome_errato)), "il pattern del nome non è applicato"
    senza_schema = {k: v for k, v in manifest.items() if k != "$schema"}
    assert list(validatore.iter_errors(senza_schema)), "$schema deve essere obbligatorio"
