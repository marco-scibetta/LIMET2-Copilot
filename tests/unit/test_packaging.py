"""Repository packaging tests (TST-13): tree, catalog, manifest, versions, no Claude traces, no state."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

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
    "plugins/limet2-copilot/lib/limet2/mcp",
    "plugins/limet2-copilot/mcp",
    "plugins/limet2-copilot/hooks",
    "plugins/limet2-copilot/com.github.copilot/hooks",
    "plugins/limet2-copilot/lib/limet2/hooks",
    "tests/unit",
    "tests/integration",
    "tests/bench",
    "tests/fixtures",
    "docs-limet/analisi",
    "plugins/limet2-copilot/com.github.copilot/agents",
    "plugins/limet2-copilot/rules",
    "plugins/limet2-copilot/skills",
    "plugins/limet2-copilot/playground",
]
SKILL = [
    "limet-new", "limet-task", "limet-test", "limet-bug", "limet-archive",
    "limet-analyze", "limet-cerebro", "limet-doctor", "limet-status",
    "limet-pr", "limet-setup", "limet-dashboard",
]  # fmt: skip
SKILL_CON_TEMPLATE = {"limet-new": 6, "limet-test": 3, "limet-bug": 1, "limet-archive": 1, "limet-analyze": 6}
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
    "plugins/limet2-copilot/docs/html/fragments/guide/it/panoramica.json",
    "plugins/limet2-copilot/docs/html/fragments/guide/en/panoramica.json",
    "plugins/limet2-copilot/docs/html/it/manuale/index.html",
    "plugins/limet2-copilot/docs/html/it/manuale/playground.html",
    "plugins/limet2-copilot/docs/html/fragments/manuale/it/index.json",
    "plugins/limet2-copilot/docs/html/fragments/manuale/it/playground.json",
    "plugins/limet2-copilot/docs/html/en/manuale/index.html",
    "plugins/limet2-copilot/docs/html/en/manuale/playground.html",
    "plugins/limet2-copilot/docs/html/fragments/manuale/en/index.json",
    "plugins/limet2-copilot/docs/html/fragments/manuale/en/playground.json",
    "plugins/limet2-copilot/playground/README.md",
    "plugins/limet2-copilot/playground/exercises.json",
    "plugins/limet2-copilot/playground/exercises.schema.json",
    "plugins/limet2-copilot/playground/report.schema.json",
    "plugins/limet2-copilot/playground/pg-shop/README.md",
    "plugins/limet2-copilot/playground/pg-lib/README.md",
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
    "tests/unit/test_setup_qdrant.py",
    "tests/unit/test_setup_modalita.py",
    "tests/unit/test_setup_ollama_config.py",
    "tests/amb02.py",
    "tests/conftest.py",
    "tests/fixtures/fake_ollama.py",
    "tests/integration/test_amb02_protezione.py",
    "tests/integration/test_setup_completo.py",
    "tests/unit/test_fake_ollama.py",
    "pytest.ini",
    "tests/fixtures/probe_mcp.py",
    "tests/unit/test_probe_mcp.py",
    "plugins/limet2-copilot/lib/limet2/mcp/__init__.py",
    "plugins/limet2-copilot/lib/limet2/mcp/project.py",
    "tests/unit/test_mcp_project.py",
    "plugins/limet2-copilot/lib/limet2/launcher.py",
    "plugins/limet2-copilot/mcp/launch.py",
    "plugins/limet2-copilot/mcp.json",
    "tests/fixtures/schemas/mcp.schema.json",
    "tests/unit/test_mcp_json.py",
    "tests/unit/test_launcher.py",
    "tests/integration/test_launcher_windows.py",
    "plugins/limet2-copilot/lib/limet2/mcp/rpc.py",
    "tests/unit/test_mcp_rpc.py",
    "plugins/limet2-copilot/lib/limet2/qdrant.py",
    "tests/fixtures/fake_qdrant.py",
    "tests/unit/test_qdrant.py",
    "tests/unit/test_qdrant_start.py",
    "tests/integration/test_qdrant_reale.py",
    "plugins/limet2-copilot/lib/limet2/embed.py",
    "tests/unit/test_embed.py",
    "plugins/limet2-copilot/lib/limet2/convert.py",
    "tests/unit/test_convert.py",
    "plugins/limet2-copilot/lib/limet2/ingest.py",
    "tests/unit/test_ingest.py",
    "plugins/limet2-copilot/lib/limet2/mcp/cerebro.py",
    "tests/unit/test_mcp_cerebro.py",
    "plugins/limet2-copilot/lib/limet2/mcp/db.py",
    "tests/unit/test_mcp_db.py",
    "tests/integration/test_db_postgres.py",
    "plugins/limet2-copilot/lib/limet2/graph.py",
    "tests/unit/test_graph.py",
    "plugins/limet2-copilot/lib/limet2/mcp/graphify.py",
    "tests/unit/test_mcp_graphify.py",
    "plugins/limet2-copilot/lib/limet2/cerebro_cli.py",
    "plugins/limet2-copilot/scripts/cerebro.py",
    "tests/unit/test_cerebro_cli.py",
    "tests/fixtures/ambiente_qdrant.py",
    "tests/integration/test_mcp_stdio.py",
    "tests/integration/test_cerebro_qdrant.py",
    "tests/integration/test_ingest_stabilita.py",
    "tests/bench/test_bench_cerebro.py",
    "plugins/limet2-copilot/com.github.copilot/hooks/hooks.json",
    "plugins/limet2-copilot/hooks/limet_hook.py",
    "plugins/limet2-copilot/lib/limet2/hookio.py",
    "plugins/limet2-copilot/lib/limet2/cycle.py",
    "plugins/limet2-copilot/lib/limet2/guardrail.py",
    "plugins/limet2-copilot/lib/limet2/hooks/__init__.py",
    "plugins/limet2-copilot/lib/limet2/hooks/__main__.py",
    "plugins/limet2-copilot/lib/limet2/hooks/changelog.py",
    "plugins/limet2-copilot/lib/limet2/hooks/context.py",
    "plugins/limet2-copilot/lib/limet2/hooks/snapshot.py",
    "plugins/limet2-copilot/lib/limet2/hooks/intent.py",
    "plugins/limet2-copilot/lib/limet2/hooks/qdrant_start.py",
    "tests/unit/test_hooks_json.py",
    "plugins/limet2-copilot/lib/limet2/cli.py",
    "plugins/limet2-copilot/lib/limet2/instructions.py",
    "plugins/limet2-copilot/scripts/limet.py",
    "plugins/limet2-copilot/rules/limet-rules.md",
    "plugins/limet2-copilot/com.github.copilot/agents/limet-writer.agent.md",
    "plugins/limet2-copilot/com.github.copilot/agents/limet-gate.agent.md",
    "plugins/limet2-copilot/com.github.copilot/agents/limet-analyzer.agent.md",
    "tests/unit/test_cli.py",
    "tests/unit/test_cycle.py",
    "tests/unit/test_instructions.py",
    "tests/unit/test_rules.py",
    "tests/unit/test_agents.py",
    "tests/unit/test_skills_cycle.py",
    "tests/unit/test_skills_support.py",
    "tests/unit/test_templates.py",
    "tests/unit/test_fsutil.py",
    *[f"plugins/limet2-copilot/skills/{s}/SKILL.md" for s in SKILL],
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


def test_guide_html_nel_plugin_e_controllate_in_ci():
    html = RADICE / "plugins" / "limet2-copilot" / "docs" / "html"
    for lingua in ("it", "en"):
        assert (html / lingua / "panoramica.html").is_file(), f"manca la guida {lingua}"
    # Sources and generator stay outside the installed plugin.
    assert not (RADICE / "plugins" / "limet2-copilot" / "docs-src").exists()
    assert not (RADICE / "plugins" / "limet2-copilot" / "tools").exists()
    ci = (RADICE / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "tools/build_docs.py --book all --check" in ci
    attributi = (RADICE / ".gitattributes").read_text(encoding="utf-8")
    assert "plugins/limet2-copilot/docs/html/** text eol=lf" in attributi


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


def test_skill_frontmatter_is_valid_yaml():
    for skill in SKILL:
        path = RADICE / "plugins" / "limet2-copilot" / "skills" / skill / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        match = re.match(r"---\n(.*?)\n---\n", text, re.S)
        assert match, f"{skill}: frontmatter mancante"
        data = yaml.safe_load(match.group(1))
        assert data["name"] == skill
        assert isinstance(data["description"], str) and data["description"]


PLUGIN = RADICE / "plugins" / "limet2-copilot"
CONTRIBUTING = RADICE / "CONTRIBUTING.md"
# Exception E-01: only the doctor names the other product, to warn about coexistence (RF-29).
ECCEZIONI_CLAUDE = frozenset({"lib/limet2/doctor.py"})


def _tracce_claude(radice: Path, consentiti: frozenset[str] = frozenset()) -> list[str]:
    """Every file or folder name and every line containing "claude", in any letter case (RM-04)."""
    trovate = []
    for percorso in sorted(radice.rglob("*")):
        relativo = percorso.relative_to(radice).as_posix()
        if "claude" in relativo.lower():
            trovate.append(f"{relativo}: nel nome")
        if percorso.is_file() and relativo not in consentiti:
            for n, riga in enumerate(percorso.read_bytes().lower().split(b"\n"), start=1):
                if b"claude" in riga:
                    trovate.append(f"{relativo}:{n}")
    return trovate


def test_nessuna_traccia_claude(tmp_path):
    trovate = _tracce_claude(PLUGIN, ECCEZIONI_CLAUDE)
    assert not trovate, "tracce di Claude nel plugin (RM-04): " + "; ".join(trovate)

    # E-01 is needed and confined: without it the doctor is found, and no other file is exempt.
    assert ECCEZIONI_CLAUDE == {"lib/limet2/doctor.py"}
    senza = _tracce_claude(PLUGIN)
    assert senza and all(t.startswith("lib/limet2/doctor.py:") for t in senza)

    # The guardrail must really catch the cases of RM-04.
    (tmp_path / "setup.py").write_text("x = 1\n# come CLAUDE_PLUGIN_ROOT\n", encoding="utf-8")
    assert _tracce_claude(tmp_path) == ["setup.py:2"]
    assert _tracce_claude(tmp_path, frozenset({"setup.py"})) == []
    (tmp_path / "altro.py").write_text("# claude\n", encoding="utf-8")
    assert _tracce_claude(tmp_path, frozenset({"setup.py"})) == ["altro.py:1"]
    (tmp_path / ".claude-plugin").mkdir()
    (tmp_path / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("", encoding="utf-8")
    nomi = [t for t in _tracce_claude(tmp_path) if t.endswith("nel nome")]
    assert sorted(nomi) == [
        ".claude-plugin/plugin.json: nel nome",
        ".claude-plugin: nel nome",
        "CLAUDE.md: nel nome",
    ]


def _claude_md_in_radice(radice: Path) -> list[str]:
    return [p.name for p in radice.iterdir() if p.name.lower() == "claude.md"]


def test_nessun_claude_md_nella_radice(tmp_path):
    # Guard decided by the SUPERVISORE: the repository must not carry a CLAUDE.md.
    assert _claude_md_in_radice(RADICE) == []
    (tmp_path / "Claude.md").write_text("", encoding="utf-8")
    assert _claude_md_in_radice(tmp_path) == ["Claude.md"]


def _errore_tag(tag: str, versione: str) -> str | None:
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        return f"il tag '{tag}' non ha la forma vX.Y.Z"
    if tag[1:] != versione:
        return f"il tag '{tag}' non coincide con la versione {versione}"
    return None


@pytest.mark.skipif(
    os.environ.get("GITHUB_REF_TYPE") != "tag",
    reason="GITHUB_REF_TYPE non è 'tag': il controllo vale solo su un tag (RM-05)",
)
def test_tag_coerente():
    errore = _errore_tag(os.environ.get("GITHUB_REF_NAME", ""), _json(MANIFEST)["version"])
    assert errore is None, errore


def test_errore_tag():
    assert _errore_tag("v0.1.0", "0.1.0") is None
    assert "non coincide" in _errore_tag("v0.2.0", "0.1.0")
    assert "non ha la forma" in _errore_tag("0.1.0", "0.1.0")
    assert "non ha la forma" in _errore_tag("v0.1", "0.1.0")
    assert "non ha la forma" in _errore_tag("", "0.1.0")


NOMI_DI_STATO = {".dev-home", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
SUFFISSI_DI_STATO = {".pyc", ".tmp", ".log", ".db", ".sqlite", ".pid"}


def _dipendenze_frontend(p: Path, radice: Path) -> bool:
    # npm ci in the frontend folder is git-ignored and never packaged (see test_dashboard_package.py).
    return Path("dashboard", "frontend", "node_modules") in [Path(*p.relative_to(radice).parts[:i]) for i in range(1, len(p.relative_to(radice).parts) + 1)]


def _stato_nel_plugin(radice: Path) -> list[str]:
    return [
        p.relative_to(radice).as_posix()
        for p in sorted(radice.rglob("*"))
        if not _dipendenze_frontend(p, radice)
        and (p.name in NOMI_DI_STATO or (p.is_file() and p.suffix.lower() in SUFFISSI_DI_STATO))
    ]


def test_bug_16_nessuno_stato_nel_plugin(albero_plugin_invariato, tmp_path):
    stato = _stato_nel_plugin(albero_plugin_invariato)
    assert not stato, "stato dentro la cartella del plugin (RM-06): " + ", ".join(stato)

    # The check must really catch state (BUG-16: a venv created inside the plugin).
    (tmp_path / ".dev-home" / "venv").mkdir(parents=True)
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "x.pyc").write_bytes(b"")
    (tmp_path / "lib" / "x.py").write_text("", encoding="utf-8")
    (tmp_path / "dashboard" / "frontend" / "node_modules" / "a").mkdir(parents=True)
    (tmp_path / "lib" / "node_modules").mkdir()
    assert _stato_nel_plugin(tmp_path) == [".dev-home", "lib/node_modules", "lib/x.pyc"]


COMANDI_CONTRIBUTING = [
    '$env:UV_PROJECT_ENVIRONMENT = "$PWD\\.dev-home\\venv"',
    "uv sync --project plugins/limet2-copilot --frozen",
    "uv run --project plugins/limet2-copilot --frozen pytest tests/<area>/test_x.py",
    "uv run --project plugins/limet2-copilot --frozen pytest tests/<area>/test_x.py::test_y",
    "copilot --plugin-dir plugins/limet2-copilot",
    "copilot plugin disable limet2-copilot",
    "copilot plugin enable limet2-copilot",
]


def _problemi_contributing(testo: str) -> list[str]:
    problemi = [f"manca il comando: {c}" for c in COMANDI_CONTRIBUTING if c not in testo]
    problemi += [
        f"riga {n}: pip install (solo uv, DEC-12)"
        for n, riga in enumerate(testo.splitlines(), start=1)
        if re.search(r"\bpip3?\s+install\b", riga, re.IGNORECASE)
    ]
    return problemi


def test_contributing_comandi():
    problemi = _problemi_contributing(CONTRIBUTING.read_text(encoding="utf-8"))
    assert not problemi, "CONTRIBUTING.md: " + "; ".join(problemi)

    # The check must really fail on a missing command and on pip install (AC-04).
    completo = "\n".join(COMANDI_CONTRIBUTING)
    assert _problemi_contributing(completo) == []
    assert _problemi_contributing(completo.replace("--frozen", "")) != []
    assert _problemi_contributing(completo + "\npip install pytest\n") == ["riga 8: pip install (solo uv, DEC-12)"]


# --- 0004: cycle skills, agents, rules and templates in the package (T57) ----------------------


def test_skill_esattamente_quelle_attese():
    presenti = sorted(p.name for p in (PLUGIN / "skills").iterdir() if p.is_dir())
    assert presenti == sorted(SKILL)


def test_template_per_skill_in_italiano_e_inglese():
    for skill in SKILL:
        for lingua in ("it", "en"):
            cartella = PLUGIN / "skills" / skill / "templates" / lingua
            trovati = len(list(cartella.glob("*_TEMPLATE.md"))) if cartella.is_dir() else 0
            assert trovati == SKILL_CON_TEMPLATE.get(skill, 0), f"{skill}/{lingua}: {trovati} template"


def test_changelog_e_install_citano_skill_e_agenti():
    changelog = (RADICE / "CHANGELOG.md").read_text(encoding="utf-8").split("## [0.1.0]")[0]
    install = (RADICE / "INSTALL.md").read_text(encoding="utf-8")
    for nome in [*SKILL, "limet-writer", "limet-gate", "limet-analyzer"]:
        assert f"`{nome}`" in install, f"INSTALL.md non cita {nome}"
    for nome in SKILL:
        assert nome in changelog, f"CHANGELOG [Unreleased] non cita {nome}"
    assert "doctor" in install and "limet2-copilot:" in install


@pytest.mark.skipif(shutil.which("git") is None, reason="git non disponibile")
def test_nessun_file_compilato_tracciato():
    r = subprocess.run(["git", "ls-files", "plugins", "tests"], cwd=RADICE, capture_output=True, text=True)
    assert r.returncode == 0
    assert [f for f in r.stdout.splitlines() if "__pycache__" in f or f.endswith(".pyc")] == []