"""CI workflow checks (SPEC-ambienti-ci AC-05): the file is read as YAML, never run."""

import re
from pathlib import Path

import yaml

RADICE = Path(__file__).resolve().parents[2]
WORKFLOW = RADICE / ".github" / "workflows" / "ci.yml"
SISTEMI = {"windows-latest", "ubuntu-latest", "macos-latest"}
SHA = re.compile(r"[0-9a-f]{40}")


def _carica() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _trigger(dati: dict) -> dict:
    # PyYAML legge la chiave `on` come booleano True (YAML 1.1).
    return dati["on"] if "on" in dati else dati[True]


def _comandi(job: dict) -> list[str]:
    return [passo["run"] for passo in job["steps"] if "run" in passo]


def test_matrice_tre_os():
    dati = _carica()
    assert set(dati["jobs"]["test"]["strategy"]["matrix"]["os"]) == SISTEMI
    assert dati["jobs"]["test"]["runs-on"] == "${{ matrix.os }}"
    assert dati["jobs"]["test"]["strategy"]["fail-fast"] is False
    trigger = _trigger(dati)
    assert "pull_request" in trigger
    assert trigger["push"]["tags"] == ["v*"]
    assert trigger["push"]["branches"] == ["**"]


def test_passi_obbligatori():
    dati = _carica()
    job = dati["jobs"]["test"]
    usati = [passo["uses"] for passo in job["steps"] if "uses" in passo]
    assert any(u.startswith("actions/checkout@") for u in usati)
    assert any(u.startswith("astral-sh/setup-uv@") for u in usati)
    comandi = _comandi(job)
    assert comandi[0] == "uv sync --project plugins/limet2-copilot --frozen"
    unit = [c for c in comandi if 'not qdrant and not postgres and not ollama and not copilot' in c]
    assert len(unit) == 1 and unit[0].rstrip().endswith(" tests")
    completo = [c for c in comandi if "-m slow" in c]
    assert len(completo) == 1 and "tests/integration/test_setup_completo.py" in completo[0]
    assert dati["env"]["LIMET2_CI"] == "1"
    assert dati["defaults"]["run"]["shell"] == "bash"
    # Il venv di sviluppo sta fuori dal plugin (RM-06): percorso assoluto.
    assert dati["env"]["UV_PROJECT_ENVIRONMENT"].startswith("${{ github.workspace }}")
    ultimo = job["steps"][-1]
    assert ultimo["if"] == "always()" and ultimo["uses"].startswith("actions/upload-artifact@")
    assert "logs" in ultimo["with"]["path"]
    assert all("pip install" not in c for c in comandi)


def test_job_versione_solo_sui_tag():
    job = _carica()["jobs"]["version"]
    assert "github.ref_type == 'tag'" in job["if"]
    assert any("test_packaging.py::test_tag_coerente" in c for c in _comandi(job))


def test_azioni_fissate_con_sha():
    azioni = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", WORKFLOW.read_text(encoding="utf-8"), re.M)
    assert azioni, "nessuna azione trovata"
    for azione in azioni:
        nome, _, riferimento = azione.partition("@")
        assert SHA.fullmatch(riferimento), f"{nome} non è fissata con lo SHA del commit"


def test_nessun_localhost_6333():
    testo = WORKFLOW.read_text(encoding="utf-8")
    assert "6333" not in testo
    assert "services:" not in testo


def test_nessun_pull_request_target():
    # Con pull_request_target il codice di una PR esterna girerebbe con i permessi del repo.
    assert "pull_request_target" not in _trigger(_carica())
