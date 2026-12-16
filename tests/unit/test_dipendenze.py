"""Pinned dependency tests (ST-01, ST-02, TST-13)."""

import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot"
PYPROJECT = PLUGIN / "pyproject.toml"
QDRANT_LOCK = PLUGIN / "qdrant.lock"
CHIAVI_PIATTAFORMA = {"windows-x86_64", "linux-x86_64", "linux-aarch64", "macos-x86_64", "macos-aarch64"}


def _nome(requisito: str) -> str:
    return re.split(r"[\[<>=!~ ;]", requisito, maxsplit=1)[0].lower().replace("_", "-")


def _controlla(dati: dict) -> list[str]:
    errori = []
    if dati["project"].get("requires-python") != "==3.12.*":
        errori.append("requires-python deve essere ==3.12.*")
    dipendenze = dati["project"]["dependencies"]
    if "graphifyy[mcp]==0.9.32" not in dipendenze:
        errori.append("manca graphifyy[mcp]==0.9.32")
    if "qdrant-client==1.18.*" not in dipendenze:
        errori.append("manca qdrant-client==1.18.*")
    if any(_nome(d) == "python-dotenv" for d in dipendenze):
        errori.append("python-dotenv non ammesso (BUG-36)")
    dev = {_nome(d) for d in dati.get("dependency-groups", {}).get("dev", [])}
    mancanti = {"pytest", "httpx", "markdown-it-py", "jsonschema"} - dev
    if mancanti:
        errori.append(f"gruppo dev incompleto: mancano {sorted(mancanti)}")
    return errori


def _controlla_lock(dati: dict) -> list[str]:
    errori = []
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(dati.get("version", ""))):
        errori.append("version non valida")
    assets = dati.get("assets", {})
    if set(assets) != CHIAVI_PIATTAFORMA:
        errori.append(f"piattaforme errate: {sorted(assets)}")
    for chiave, voce in assets.items():
        if not voce.get("name"):
            errori.append(f"{chiave}: name mancante")
        if not re.fullmatch(r"[0-9a-f]{64}", voce.get("sha256", "")):
            errori.append(f"{chiave}: sha256 non valido")
    return errori


def test_qdrant_lock_formato():
    dati = json.loads(QDRANT_LOCK.read_text(encoding="utf-8"))
    assert _controlla_lock(dati) == []
    assert dati["version"] == "1.20.4"
    # Linux must use the static musl build (DEC-60).
    assert "musl" in dati["assets"]["linux-x86_64"]["name"]
    assert "musl" in dati["assets"]["linux-aarch64"]["name"]


def test_qdrant_lock_formato_rileva_sha256_corto():
    dati = json.loads(QDRANT_LOCK.read_text(encoding="utf-8"))
    dati["assets"]["macos-aarch64"]["sha256"] = dati["assets"]["macos-aarch64"]["sha256"][:63]
    errori = _controlla_lock(dati)
    assert any("macos-aarch64" in e and "sha256" in e for e in errori)


def test_pyproject_vincoli():
    dati = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    assert _controlla(dati) == []


def test_pyproject_vincoli_rileva_python_dotenv():
    dati = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    dati["project"]["dependencies"].append("python-dotenv>=1.0")
    errori = _controlla(dati)
    assert any("python-dotenv" in e and "BUG-36" in e for e in errori)


def test_uv_lock_allineato():
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("uv non trovato nel PATH")
    assert (PLUGIN / "uv.lock").is_file(), "manca uv.lock: lo genera il SUPERVISORE con `uv lock`"
    r = subprocess.run(
        [uv, "lock", "--check", "--project", str(PLUGIN)],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, f"uv.lock non allineato a pyproject.toml:\n{r.stderr}"
