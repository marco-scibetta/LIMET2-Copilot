"""T37: preCompact snapshot, re-injection and intent hints (U295…U304)."""

import json

import pytest

from limet2 import home as home_mod
from limet2 import hookio
from limet2 import hooks as venv_hooks
from limet2.hooks import intent, snapshot

TASKS = """# Task list

| # | Titolo | Stato |
| - | ------ | ----- |
| T1 | Fatto | done |
| T2 | In lavorazione | in_progress |
| T3 | Da fare | pending |

## Registro modifiche

| Task | File | Tipo | Cosa | Perché | Verifica |
| ---- | ---- | ---- | ---- | ------ | -------- |
{rows}
"""


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("COPILOT_PLUGIN_DATA", raising=False)


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


def make_project(tmp_path, tasks=TASKS, rows=""):
    root = tmp_path / "proj"
    folder = root / "limet" / "changes" / "0003-hook"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "TASK_LIST.md").write_text(tasks.format(rows=rows), encoding="utf-8")
    return root


@pytest.fixture
def project(tmp_path):
    return make_project(tmp_path)


def inp_of(event, root, **extra):
    return hookio.parse(json.dumps({"cwd": str(root), **extra}), event)


def snap_path(home, root):
    return home / "cache" / "hooks" / root.name / "snapshot.json"


def compact(root, home):
    return venv_hooks.HANDLERS["preCompact"](inp_of("preCompact", root, trigger="auto"), home)


def test_precompact_scrive_snapshot(project, home):
    assert compact(project, home) is None
    data = json.loads(snap_path(home, project).read_text(encoding="utf-8"))
    assert data["slug"] == "proj"
    assert data["cycle"] == "0003-hook"
    assert data["in_progress"] == {"id": "T2", "title": "In lavorazione"}
    assert [t["id"] for t in data["open"]] == ["T2", "T3"]
    assert data["pending"] is True
    assert data["date"]
    assert data["files"] == []


def test_ultimi_10_file(tmp_path, home):
    rows = "\n".join(f"| T2 | `src/f{n}.py` | modified | (auto) | x | y |" for n in range(1, 16))
    rows += "\n| T2 | `src/f3.py` | modified | (auto) | x | y |\n| — | `—` | x | x | x | x |"
    root = make_project(tmp_path, rows=rows)
    compact(root, home)
    files = json.loads(snap_path(home, root).read_text(encoding="utf-8"))["files"]
    assert len(files) == 10
    assert files[-1] == "src/f3.py"
    assert files[0] == "src/f7.py"
    assert "src/f1.py" not in files


def test_precompact_senza_ciclo_nessun_file(tmp_path, home):
    root = tmp_path / "vuoto"
    root.mkdir()
    assert compact(root, home) is None
    assert not (home / "cache").exists()


def test_precompact_ripiego_plugin_data(project, home, tmp_path, monkeypatch):
    (home / "cache").write_text("file", encoding="utf-8")
    data = tmp_path / "pd"
    monkeypatch.setenv("COPILOT_PLUGIN_DATA", str(data))
    compact(project, home)
    assert json.loads((data / "snapshot-proj.json").read_text(encoding="utf-8"))["pending"] is True
    text = snapshot.take(home, str(project))
    assert "ciclo attivo `0003-hook`" in text


def test_primo_posttooluse_reinietta(project, home):
    compact(project, home)
    out = venv_hooks.HANDLERS["postToolUse"](inp_of("postToolUse", project, toolName="view", toolResult={"resultType": "success"}), home)
    text = out["additionalContext"]
    assert "ciclo attivo `0003-hook`" in text
    assert "Task in corso: T2 — In lavorazione" in text
    assert "Task aperti: T2 (in_progress); T3 (pending)." in text
    assert json.loads(snap_path(home, project).read_text(encoding="utf-8"))["pending"] is False


def test_sessionstart_reinietta(project, home):
    compact(project, home)
    out = venv_hooks.HANDLERS["sessionStart"](inp_of("sessionStart", project), home)
    assert "contesto salvato prima della compattazione" in out["additionalContext"]
    assert json.loads(snap_path(home, project).read_text(encoding="utf-8"))["pending"] is False


def test_snapshot_consumato_non_ripete(project, home):
    compact(project, home)
    assert snapshot.take(home, str(project))
    assert snapshot.take(home, str(project)) is None
    assert venv_hooks.HANDLERS["postToolUse"](inp_of("postToolUse", project, toolName="view"), home) is None
    assert "salvato prima della compattazione" not in venv_hooks.HANDLERS["sessionStart"](inp_of("sessionStart", project), home)["additionalContext"]


def test_nuova_compattazione_riarma(project, home):
    compact(project, home)
    snapshot.take(home, str(project))
    compact(project, home)
    assert snapshot.take(home, str(project))


def test_snapshot_assente_o_rotto_nessun_contesto(project, home):
    assert snapshot.take(home, str(project)) is None
    path = snap_path(home, project)
    path.parent.mkdir(parents=True)
    path.write_text("{rotto", encoding="utf-8")
    assert snapshot.take(home, str(project)) is None
    path.write_text(json.dumps({"pending": "true"}), encoding="utf-8")
    assert snapshot.take(home, str(project)) is None


def test_snapshot_di_altro_progetto_non_iniettato(project, home, tmp_path):
    compact(project, home)
    other = tmp_path / "altro"
    other.mkdir()
    assert snapshot.take(home, str(other)) is None
    assert json.loads(snap_path(home, project).read_text(encoding="utf-8"))["pending"] is True


def test_snapshot_limitato_a_10kb(home):
    data = {"cycle": "c", "open": [{"id": f"T{n}", "status": "pending"} for n in range(5000)], "files": [], "pending": True}
    assert len(snapshot._render(data).encode("utf-8")) <= 10 * 1024


def run_intent(root, home, prompt):
    return intent.on_user_prompt(inp_of("userPromptSubmitted", root, prompt=prompt), home)


@pytest.fixture
def free(tmp_path):
    root = tmp_path / "libero"
    root.mkdir()
    return root


def test_intento_feature(free, home):
    out = run_intent(free, home, "voglio aggiungere un filtro alla lista")
    assert out["additionalContext"] == "LIMET: intento di nuova feature rilevato. Avvia il flusso spec-driven: /limet2-copilot:limet-new"
    assert "limet-new" in run_intent(free, home, "please implement a new export")["additionalContext"]


def test_intento_bug(free, home):
    assert "/limet2-copilot:limet-bug" in run_intent(free, home, "c'è un errore nel login")["additionalContext"]
    assert "/limet2-copilot:limet-bug" in run_intent(free, home, "the export is broken")["additionalContext"]


def test_bug_prima_della_feature(free, home):
    text = run_intent(free, home, "c'è un bug nella feature export")["additionalContext"]
    assert "limet-bug" in text
    assert "limet-new" not in text


def test_intento_analisi(free, home):
    assert "/limet2-copilot:limet-analyze" in run_intent(free, home, "analizza il progetto e documenta l'architettura")["additionalContext"]


def test_nessun_intento(free, home):
    assert run_intent(free, home, "che ore sono?") is None
    assert run_intent(free, home, "") is None
    assert run_intent(free, home, "contabilità e additivi") is None


def test_nome_skill_non_e_un_bug(free, home):
    assert run_intent(free, home, "/limet-bug") is None


def test_payload_senza_prompt(free, home):
    assert intent.on_user_prompt(inp_of("userPromptSubmitted", free), home) is None
    assert intent.on_user_prompt(inp_of("userPromptSubmitted", free, prompt=5), home) is None


def test_intent_off(free, home):
    (home / "config.yaml").write_text("hooks:\n  intent: false\n", encoding="utf-8")
    assert run_intent(free, home, "c'è un bug") is None


def test_feature_non_suggerita_con_ciclo_aperto(project, home):
    assert run_intent(project, home, "aggiungi una pagina") is not None
    text = run_intent(project, home, "aggiungi una pagina")["additionalContext"]
    assert "limet-new" not in text
    assert "il task T2 è in corso" in text


def test_bug_suggerito_con_ciclo_aperto(project, home):
    assert "limet-bug" in run_intent(project, home, "c'è un crash")["additionalContext"]


def test_promemoria_nel_prompt_e_interruttore(project, home):
    assert "il task T2 è in corso" in run_intent(project, home, "ok vai avanti")["additionalContext"]
    (home / "config.yaml").write_text("hooks:\n  reminder: false\n", encoding="utf-8")
    assert run_intent(project, home, "ok vai avanti") is None


def test_contesto_prompt_entro_2kb(project, home):
    out = run_intent(project, home, "bug " * 10)
    assert len(out["additionalContext"].encode("utf-8")) <= 2 * 1024
    assert out["additionalContext"].startswith("LIMET: ")


def test_gestori_registrati():
    for event in ("sessionStart", "postToolUse", "preCompact", "userPromptSubmitted"):
        assert event in venv_hooks.HANDLERS
    assert home_mod.PLUGIN_DIR
