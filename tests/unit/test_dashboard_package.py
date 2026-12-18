"""U687-U692, U705-U706, U716, U722, U726-U727, U733: la build del frontend nel pacchetto e il passo Node della CI (T76, DB-09)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

RADICE = Path(__file__).resolve().parents[2]
PLUGIN = RADICE / "plugins" / "limet2-copilot"
FRONTEND = PLUGIN / "dashboard" / "frontend"
DIST = PLUGIN / "dashboard" / "dist"
CI = RADICE / ".github" / "workflows" / "ci.yml"
HA_GIT = shutil.which("git") is not None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=RADICE, capture_output=True, text=True)


def _passi() -> list[dict]:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["test"]["steps"]


def _passo(parte: str) -> dict:
    trovati = [p for p in _passi() if parte in p.get("name", "")]
    assert len(trovati) == 1, f"{parte!r}: {len(trovati)} passi"
    return trovati[0]


@pytest.mark.skipif(not HA_GIT, reason="git non disponibile")
def test_u687_la_build_non_e_ignorata_da_git_e_index_e_tracciato():
    files = [p for p in DIST.rglob("*") if p.is_file()]
    assert any(p.name == "index.html" for p in files)
    for p in files:
        r = _git("check-ignore", "-q", "--no-index", str(p.relative_to(RADICE)))
        assert r.returncode == 1, f"{p} è ignorato da git"
    assert "dashboard/dist/index.html" in _git("ls-files", "plugins/limet2-copilot/dashboard/dist").stdout


def test_u688_il_lockfile_riflette_package_json_e_la_versione_del_plugin():
    from limet2 import __version__

    package = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((FRONTEND / "package-lock.json").read_text(encoding="utf-8"))
    root = lock["packages"][""]
    assert lock["lockfileVersion"] == 3
    assert root["dependencies"] == package["dependencies"]
    assert root["devDependencies"] == package["devDependencies"]
    assert package["version"] == root["version"] == lock["version"] == __version__
    for name in [*package["dependencies"], *package["devDependencies"]]:
        assert f"node_modules/{name}" in lock["packages"], f"{name} manca dal lockfile"


def test_u689_le_dipendenze_hanno_intervalli_semver_e_nessuna_sorgente_remota():
    package = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
    for name, spec in {**package["dependencies"], **package["devDependencies"]}.items():
        assert re.fullmatch(r"\^\d+\.\d+\.\d+", spec), f"{name}: {spec}"
    lock = json.loads((FRONTEND / "package-lock.json").read_text(encoding="utf-8"))
    for path, entry in lock["packages"].items():
        if path:
            assert entry.get("resolved", "https://registry.npmjs.org/").startswith("https://registry.npmjs.org/"), path


@pytest.mark.skipif(not HA_GIT, reason="git non disponibile")
def test_u690_nessun_node_modules_tracciato_e_la_cartella_e_ignorata():
    tracciati = _git("ls-files").stdout.splitlines()
    assert not [p for p in tracciati if "node_modules/" in p]
    r = _git("check-ignore", "-q", "--no-index", "plugins/limet2-copilot/dashboard/frontend/node_modules/x/index.js")
    assert r.returncode == 0


def test_u691_la_ci_ha_il_passo_node_con_azione_fissata_e_comandi_in_ordine():
    passi = _passi()
    nomi = [p.get("name", "") for p in passi]
    setup = _passo("Set up Node")
    assert re.fullmatch(r"actions/setup-node@[0-9a-f]{40}", setup["uses"]), setup["uses"]
    assert setup["with"]["node-version"]
    front = _passo("frontend, types and tests")
    assert front["working-directory"] == "plugins/limet2-copilot/dashboard/frontend"
    run = front["run"]
    assert run.index("npm ci") < run.index("tsc --noEmit") < run.index("vitest run")
    assert nomi.index("Set up Node") < nomi.index(front["name"]) < nomi.index("Unit, packaging and secrets tests")


def test_u692_il_confronto_con_dist_gira_solo_su_ubuntu_dopo_la_build_e_vede_anche_i_file_nuovi():
    passo = _passo("matches the committed dist")
    assert "ubuntu" in passo["if"]
    assert passo["working-directory"] == "plugins/limet2-copilot/dashboard/frontend"
    run = passo["run"]
    assert run.index("npm run build") < run.index("git diff")
    assert "../dist" in run
    assert "--ignore-all-space" in run  # index.html differs only in whitespace across OS`n    assert "--others" in run and "exit 1" in run

def _regole(css: str) -> dict[str, str]:
    regole: dict[str, str] = {}
    for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", css):
        regole[m.group(1).strip()] = regole.get(m.group(1).strip(), "") + m.group(2)
    return regole


def test_u705_i_contenitori_della_shell_non_hanno_larghezza_massima_fissa():
    css = (FRONTEND / "src" / "theme.css").read_text(encoding="utf-8")
    regole = _regole(css)
    for selettore in (".shell", ".main", ".topbar"):
        assert selettore in regole, f"manca {selettore}"
        assert "max-width" not in regole[selettore], selettore
    assert "prefers-reduced-motion" in css


def test_u706_le_notifiche_sono_sovrapposte_e_non_nel_flusso_della_pagina():
    css = (FRONTEND / "src" / "theme.css").read_text(encoding="utf-8")
    regole = _regole(css)
    assert "position: fixed" in regole[".toasts"]
    assert ".alerts" not in regole
    app = (FRONTEND / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'className="alerts"' not in app and "<Toasts" in app

def test_u716_la_home_usa_tutta_la_larghezza_e_non_ha_testo_chiave_orfano():
    css = (FRONTEND / "src" / "theme.css").read_text(encoding="utf-8")
    regole = _regole(css)
    for selettore in (".home", ".tiles", ".home-grid", ".home-side"):
        assert selettore in regole, f"manca {selettore}"
        assert "max-width" not in regole[selettore], selettore
    assert "repeat(auto-fit" in regole[".tiles"]
    home = (FRONTEND / "src" / "views" / "Home.tsx").read_text(encoding="utf-8")
    assert "ContextPanel" not in home
    assert not (FRONTEND / "src" / "views" / "ContextPanel.tsx").exists()

def test_u722_cerca_e_artefatti_affiancano_elenco_e_anteprima_a_tutta_larghezza():
    regole = _regole((FRONTEND / "src" / "theme.css").read_text(encoding="utf-8"))
    for selettore in (".split-pane", ".pane", ".searchbar"):
        assert selettore in regole, f"manca {selettore}"
        assert "max-width" not in regole[selettore], selettore
    assert "grid-template-columns: minmax(280px, 1fr) minmax(0, 2fr)" in regole[".split-pane"]
    assert "overflow: auto" in regole[".pane"]
    viste = FRONTEND / "src" / "views"
    for nome in ("Search.tsx", "Artifacts.tsx"):
        sorgente = (viste / nome).read_text(encoding="utf-8")
        assert 'className="split-pane"' in sorgente, nome
        assert 'className="card searchbar"' in sorgente, nome
        assert 'className="card form"' not in sorgente, nome

def test_u726_altro_usa_tab_segmentati_e_log_a_tutta_altezza():
    regole = _regole((FRONTEND / "src" / "theme.css").read_text(encoding="utf-8"))
    assert "calc(100vh" in regole[".joblog"]
    assert "50vh" not in regole[".joblog"]
    assert "max-width" not in regole[".two-col"]
    sorgente = (FRONTEND / "src" / "views" / "Other.tsx").read_text(encoding="utf-8")
    assert 'className="segmented"' in sorgente
    assert 'className="tabs"' not in sorgente
    assert 'className="split-pane"' in sorgente


def test_u727_integrazioni_ordina_le_schede_per_gravita():
    sorgente = (FRONTEND / "src" / "views" / "Integrations.tsx").read_text(encoding="utf-8")
    assert "bySeverity(entries)" in sorgente

def test_u733_impostazioni_ha_elenco_sezioni_a_sinistra_campi_a_due_colonne_e_barra_di_salvataggio():
    regole = _regole((FRONTEND / "src" / "theme.css").read_text(encoding="utf-8"))
    assert "180px" in regole[".settings"]
    assert "repeat(2, minmax(0, 1fr))" in regole[".field-grid"]
    assert "position: sticky" in regole[".savebar"]
    assert "position: sticky" in regole[".sidenav"]
    assert "max-width" not in regole[".settings"]
    sorgente = (FRONTEND / "src" / "views" / "Settings.tsx").read_text(encoding="utf-8")
    assert 'className="sidenav"' in sorgente
    assert 'className="savebar"' in sorgente
    assert 'className="tabs"' not in sorgente
