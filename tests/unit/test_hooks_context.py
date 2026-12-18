"""T36: session context from sessionStart (U283…U294)."""

import hashlib
import json

import pytest

from limet2 import home as home_mod
from limet2 import hookio
from limet2 import hooks as venv_hooks
from limet2.hooks import context

TASKS = """# Task list

| # | Titolo | Stato |
| - | ------ | ----- |
| T1 | Fatto | done |
| T2 | In lavorazione | in_progress |
| T3 | Da fare | pending |
| T4 | Fermo | blocked |

## Registro modifiche

| Task | File | Tipo | Cosa | Perché | Verifica |
| ---- | ---- | ---- | ---- | ------ | -------- |
"""


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("LIMET2_PLUGIN_ROOT", raising=False)


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def project(tmp_path, home):
    root = tmp_path / "proj"
    folder = root / "limet" / "changes" / "0003-hook"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text(TASKS, encoding="utf-8")
    register(home, {"demo": {"root": str(root)}})
    return root


def register(home, projects):
    (home / "projects.json").write_text(json.dumps(projects), encoding="utf-8")


def mark_env_ok(home):
    paths = home_mod.paths(home)
    paths.venv.mkdir(parents=True)
    sha = hashlib.sha256((home_mod.PLUGIN_DIR / "uv.lock").read_bytes()).hexdigest()
    paths.venv_marker.write_text(json.dumps({"uv_lock_sha256": sha}), encoding="utf-8")


def start(root, home, source="startup"):
    payload = {"cwd": str(root), "source": source}
    inp = hookio.parse(json.dumps(payload), "sessionStart")
    return context.on_session_start(inp, home)


def text_of(out):
    assert set(out) == {"additionalContext"}
    return out["additionalContext"]


def test_ciclo_attivo_e_task_aperti(project, home):
    text = text_of(start(project, home))
    assert "LIMET: ciclo attivo `0003-hook` — task aperti: " in text
    for open_task in ("T2 (in corso): In lavorazione", "T3: Da fare", "T4 (bloccato): Fermo"):
        assert open_task in text
    assert "Fatto" not in text


def test_task_in_progress_evidenziato(project, home):
    text = text_of(start(project, home))
    assert "T2 (in corso)" in text
    assert "T3 (in corso)" not in text
    assert "Promemoria: il task T2 è in corso" in text


def test_radice_plugin_presente(project, home):
    text = text_of(start(project, home))
    assert text.splitlines()[0] == f"LIMET2-Copilot: radice del plugin `{home_mod.PLUGIN_DIR}`."


def test_radice_plugin_da_variabile(project, home, monkeypatch, tmp_path):
    monkeypatch.setenv("LIMET2_PLUGIN_ROOT", str(tmp_path / "altro"))
    assert str(tmp_path / "altro") in text_of(start(project, home))


def test_nessun_ciclo(tmp_path, home):
    root = tmp_path / "senza"
    root.mkdir()
    register(home, {"demo": {"root": str(root)}})
    text = text_of(start(root, home))
    assert "radice del plugin" in text
    assert "progetto registrato `demo`" in text
    assert "ciclo attivo" not in text


def test_nessun_task_aperto(project, home):
    path = project / "limet" / "changes" / "0003-hook" / "TASK_LIST.md"
    path.write_text(TASKS.replace("in_progress", "done").replace("pending", "done").replace("blocked", "done"), encoding="utf-8")
    text = text_of(start(project, home))
    assert "nessun task aperto" in text
    assert "Promemoria" not in text


def test_progetto_non_risolto(project, home, tmp_path):
    other = tmp_path / "estraneo"
    other.mkdir()
    text = text_of(start(other, home))
    assert "radice del plugin" in text
    assert "progetto registrato" not in text
    assert "ciclo attivo" not in text
    assert "Promemoria" not in text
    assert "setup" in text


def test_registro_progetti_illeggibile(project, home):
    (home / "projects.json").write_text("{rotto", encoding="utf-8")
    text = text_of(start(project, home))
    assert "radice del plugin" in text
    assert "ciclo attivo" not in text


def test_avviso_setup_marcatore_mancante(project, home):
    text = text_of(start(project, home))
    assert "ambiente non installato" in text
    assert "setup" in text.splitlines()[-1]


def test_nessun_avviso_con_ambiente_allineato(project, home):
    mark_env_ok(home)
    text = text_of(start(project, home))
    assert "ambiente non" not in text
    assert "setup" not in text


def test_avviso_ambiente_non_allineato(project, home):
    mark_env_ok(home)
    marker = home_mod.paths(home).venv_marker
    marker.write_text(json.dumps({"uv_lock_sha256": "0" * 64}), encoding="utf-8")
    assert "--sync" in text_of(start(project, home))


def test_progetti_collegati(project, home, tmp_path):
    register(home, {"demo": {"root": str(project), "linked": ["alfa", "beta"]}, "alfa": {"root": str(tmp_path / "a")}, "beta": {"root": str(tmp_path / "b")}})
    text = text_of(start(project, home))
    assert "Progetti collegati: alfa, beta" in text
    assert "`cerebro_search`" in text
    assert "`project=demo`" in text


def test_nessun_collegato_nessun_invito(project, home):
    text = text_of(start(project, home))
    assert "collegat" not in text
    assert "cerebro_search" not in text


def test_progetto_piu_specifico_vince(project, home, tmp_path):
    inner = project / "sub"
    inner.mkdir()
    register(home, {"demo": {"root": str(project)}, "inner": {"root": str(inner)}})
    assert "progetto registrato `inner`" in text_of(start(inner, home))


def test_promemoria_con_in_progress(project, home):
    assert "Promemoria: il task T2" in text_of(start(project, home))


def test_promemoria_off_con_reminder_no(project, home):
    (home / "config.yaml").write_text("hooks:\n  reminder: false\n", encoding="utf-8")
    text = text_of(start(project, home))
    assert "Promemoria" not in text
    assert "T2 (in corso)" in text


def test_nessun_campo_di_continuazione(project, home):
    out = start(project, home)
    assert list(out) == ["additionalContext"]
    assert isinstance(out["additionalContext"], str)
    lowered = json.dumps(out).lower()
    for forbidden in ("continue", "stopreason", "decision", "followup"):
        assert forbidden not in lowered


def test_contesto_entro_10kb(project, home):
    rows = "\n".join(f"| T{n} | {'Titolo molto lungo ' * 10} | pending |" for n in range(10, 600))
    path = project / "limet" / "changes" / "0003-hook" / "TASK_LIST.md"
    path.write_text(TASKS.replace("| T4 | Fermo | blocked |", "| T4 | Fermo | blocked |\n" + rows), encoding="utf-8")
    text = text_of(start(project, home))
    assert len(text.encode("utf-8")) <= 10 * 1024
    assert "T2 (in corso)" in text
    assert "… altri" in text
    assert "Promemoria" in text


def test_source_non_cambia_il_contenuto(project, home):
    assert start(project, home, "resume") == start(project, home, "new") == start(project, home, "startup")


def test_sessione_senza_cwd_non_fallisce(home):
    inp = hookio.parse(json.dumps({}), "sessionStart")
    text = text_of(context.on_session_start(inp, home))
    assert "radice del plugin" in text


def test_dispatch_session_start_unisce_coda_e_contesto(project, home):
    out = venv_hooks.dispatch("sessionStart", json.dumps({"cwd": str(project)}).encode(), home)
    assert "ciclo attivo `0003-hook`" in out["additionalContext"]


def test_un_passo_che_fallisce_non_ferma_gli_altri(project, home, monkeypatch):
    def boom(inp, h):
        raise RuntimeError("x")

    monkeypatch.setattr(venv_hooks, "SESSION_START_STEPS", [boom, context.on_session_start])
    out = venv_hooks.dispatch("sessionStart", json.dumps({"cwd": str(project)}).encode(), home)
    assert "radice del plugin" in out["additionalContext"]
