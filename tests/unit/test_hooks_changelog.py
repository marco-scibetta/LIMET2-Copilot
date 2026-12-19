"""T35: automatic change log and its queue (U266…U282)."""

import json
from pathlib import Path

import pytest

from limet2 import cycle, hookio
from limet2.hooks import changelog

TASK_LIST = """# Task list

| # | Titolo | Stato |
| - | ------ | ----- |
| T1 | Primo | done |
| T2 | Secondo | in_progress |

## Registro modifiche

| Task | File | Tipo | Cosa | Perché | Verifica |
| ---- | ---- | ---- | ---- | ------ | -------- |
| T1 | `src/old.py` | created | x | y | z |

## Altro

fine
"""


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proj"
    folder = root / "limet" / "changes" / "0001-x"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text(TASK_LIST, encoding="utf-8")
    return root


def task_list_of(root) -> Path:
    return root / "limet" / "changes" / "0001-x" / "TASK_LIST.md"


def rows_of(root) -> list[list[str]]:
    return cycle.registry_rows(task_list_of(root).read_text(encoding="utf-8"))


def post(root, tool, args, home, result="success", camel=True):
    if camel:
        payload = {"cwd": str(root), "toolName": tool, "toolArgs": args, "toolResult": {"resultType": result}}
    else:
        payload = {"cwd": str(root), "tool_name": tool, "tool_input": args, "tool_result": {"result_type": result}}
    inp = hookio.parse(json.dumps(payload), "postToolUse")
    return changelog.on_post_tool_use(inp, home)


def paths_in_log(root):
    return [cycle._clean(r[1]) for r in rows_of(root)]


def test_riga_per_edit(project, home):
    post(project, "edit", {"path": str(project / "src" / "a.py")}, home)
    rows = rows_of(project)
    assert rows[-1] == ["T2", "`src/a.py`", "modified", "(auto)", "(to complete)", "(to verify)"]
    assert len(rows) == 2
    text = task_list_of(project).read_text(encoding="utf-8")
    assert text.index("src/a.py") < text.index("## Altro")


def test_create_e_add_file_created(project, home):
    post(project, "create", {"path": str(project / "n.py")}, home)
    patch = "*** Begin Patch\n*** Add File: " + str(project / "m.py") + "\n+x\n*** End Patch"
    post(project, "apply_patch", patch, home)
    kinds = {cycle._clean(r[1]): r[2] for r in rows_of(project)}
    assert kinds["n.py"] == "created"
    assert kinds["m.py"] == "created"


def test_apply_patch_piu_file(project, home):
    patch = (
        "*** Begin Patch\n*** Update File: src/a.py\n@@\n-a\n+b\n"
        "*** Add File: src/b.py\n+x\n*** Update File: src/c.py\n@@\n-a\n+b\n*** End Patch"
    )
    post(project, "apply_patch", patch, home)
    got = {cycle._clean(r[1]): r[2] for r in rows_of(project)[1:]}
    assert got == {"src/a.py": "modified", "src/b.py": "created", "src/c.py": "modified"}


@pytest.mark.parametrize("key", ["path", "file_path", "filePath"])
def test_candidati_path_file_path_filepath(project, home, key):
    post(project, "edit", {key: "src/k.py"}, home)
    assert paths_in_log(project)[-1] == "src/k.py"


@pytest.mark.parametrize("tool,kind", [("Edit", "modified"), ("Write", "created")])
def test_alias_Edit_Write(project, home, tool, kind):
    post(project, tool, {"file_path": str(project / "z.py")}, home, camel=False)
    assert rows_of(project)[-1][2] == kind


def test_intestazione_change_log_inglese(project, home):
    path = task_list_of(project)
    path.write_text(TASK_LIST.replace("## Registro modifiche", "## change log"), encoding="utf-8")
    post(project, "edit", {"path": "a.py"}, home)
    assert paths_in_log(project)[-1] == "a.py"


def test_accorpamento_per_percorso_e_task(project, home):
    post(project, "edit", {"path": "a.py"}, home)
    post(project, "edit", {"path": str(project / "a.py")}, home)
    post(project, "edit", {"path": "aa.py"}, home)
    post(project, "edit", {"path": "src/old.py"}, home)
    got = paths_in_log(project)
    assert got.count("a.py") == 1
    assert got.count("aa.py") == 1
    assert len(rows_of(project)) == 4
    assert [r[0] for r in rows_of(project)] == ["T1", "T2", "T2", "T2"]


def test_accorpamento_non_per_sottostringa(project, home):
    post(project, "edit", {"path": "src/old.py"}, home)
    post(project, "edit", {"path": "old.py"}, home)
    assert "old.py" in paths_in_log(project)


def test_stesso_file_task_diverso(project, home):
    post(project, "edit", {"path": "src/old.py"}, home)
    assert [r[0] for r in rows_of(project) if "old.py" in r[1]] == ["T1", "T2"]


def test_nessun_task_in_corso(project, home):
    path = task_list_of(project)
    path.write_text(TASK_LIST.replace("in_progress", "pending"), encoding="utf-8")
    post(project, "edit", {"path": "a.py"}, home)
    assert rows_of(project)[-1][0] == "—"


def test_percorso_windows_normalizzato(project, home):
    post(project, "edit", {"path": "src\\a.py"}, home)
    post(project, "edit", {"path": str(project / "src" / "a.py")}, home)
    assert paths_in_log(project).count("src/a.py") == 1


@pytest.mark.parametrize(
    "rel",
    [
        "limet/changes/0001-x/TASK_LIST.md",
        "limet/archive/old/x.md",
        ".git/config",
        ".github/workflows/ci.yml",
        "node_modules/p/i.js",
        "pkg/__pycache__/m.pyc",
        "dist/a.js",
        "build/a.js",
        "graphify-out/g.json",
        "../fuori.py",
    ],
)
def test_esclusioni_di_ambito(project, home, rel):
    post(project, "edit", {"path": rel}, home)
    assert len(rows_of(project)) == 1


def test_fuori_radice_assoluto(project, home, tmp_path):
    post(project, "edit", {"path": str(tmp_path / "altro" / "a.py")}, home)
    assert len(rows_of(project)) == 1


def test_file_che_inizia_con_punto_in_radice_ammesso(project, home):
    post(project, "edit", {"path": ".gitignore"}, home)
    assert paths_in_log(project)[-1] == ".gitignore"


def test_limet_fuori_da_changes_ammesso(project, home):
    post(project, "edit", {"path": "limet/ROADMAP.md"}, home)
    assert paths_in_log(project)[-1] == "limet/ROADMAP.md"


@pytest.mark.parametrize("result", ["failure", "denied", ""])
def test_risultato_non_success(project, home, result):
    post(project, "edit", {"path": "a.py"}, home, result=result)
    assert len(rows_of(project)) == 1


def test_tool_non_di_scrittura(project, home):
    post(project, "powershell", {"path": "a.py"}, home)
    post(project, "view", {"path": "a.py"}, home)
    assert len(rows_of(project)) == 1


def test_interruttore_changelog_off(project, home):
    (home / "config.yaml").write_text("hooks:\n  changelog: false\n", encoding="utf-8")
    post(project, "edit", {"path": "a.py"}, home)
    assert len(rows_of(project)) == 1
    (home / "config.yaml").write_text("hooks:\n  changelog: true\n", encoding="utf-8")
    post(project, "edit", {"path": "a.py"}, home)
    assert len(rows_of(project)) == 2


def test_percorso_assente_diagnostica(project, home):
    post(project, "edit", {"old_str": "a"}, home)
    post(project, "edit", {"path": ""}, home)
    post(project, "edit", None, home)
    assert len(rows_of(project)) == 1
    assert "nopath" in (home / "logs" / "hooks.log").read_text(encoding="utf-8")


def test_senza_task_list_nessuna_azione(tmp_path, home):
    root = tmp_path / "vuoto"
    root.mkdir()
    post(root, "edit", {"path": "a.py"}, home)
    assert not (root / "limet").exists()


def test_senza_sezione_nessuna_modifica(project, home):
    path = task_list_of(project)
    path.write_text("# T\n\n| # | Stato |\n| - | - |\n| T1 | pending |\n", encoding="utf-8")
    before = path.read_bytes()
    post(project, "edit", {"path": "a.py"}, home)
    assert path.read_bytes() == before


def test_cwd_sottocartella_risale_alla_radice(project, home):
    sub = project / "src" / "deep"
    sub.mkdir(parents=True)
    post(sub, "edit", {"path": str(project / "src" / "a.py")}, home)
    assert paths_in_log(project)[-1] == "src/a.py"


def _break_writes(monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("sandbox")

    monkeypatch.setattr(cycle, "append_registry_row", boom)


def _queue_lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def _cache_queue(home, root):
    return home / "cache" / "hooks" / changelog.project_slug(home, root) / "changelog-queue.jsonl"


def test_scrittura_fallita_va_in_coda(project, home, monkeypatch):
    _break_writes(monkeypatch)
    post(project, "edit", {"path": "src/q.py"}, home)
    assert len(rows_of(project)) == 1
    [item] = _queue_lines(_cache_queue(home, project))
    assert (item["path"], item["kind"], item["task"]) == ("src/q.py", "modified", "T2")
    assert "queued" in (home / "logs" / "hooks.log").read_text(encoding="utf-8")


def test_lock_timeout_va_in_coda(project, home, monkeypatch):
    def locked(*args, **kwargs):
        raise cycle.LockTimeout("x")

    monkeypatch.setattr(cycle, "append_registry_row", locked)
    post(project, "edit", {"path": "a.py"}, home)
    assert _cache_queue(home, project).is_file()


def test_coda_ripiego_plugin_data(project, home, tmp_path, monkeypatch):
    _break_writes(monkeypatch)
    data = tmp_path / "plugin-data"
    monkeypatch.setenv("COPILOT_PLUGIN_DATA", str(data))
    (home / "cache").write_text("non è una cartella", encoding="utf-8")
    post(project, "edit", {"path": "a.py"}, home)
    [item] = _queue_lines(data / "changelog-queue.jsonl")
    assert item["path"] == "a.py"


def test_coda_persa_senza_errori(project, home, monkeypatch):
    _break_writes(monkeypatch)
    monkeypatch.delenv("COPILOT_PLUGIN_DATA", raising=False)
    (home / "cache").write_text("x", encoding="utf-8")
    assert post(project, "edit", {"path": "a.py"}, home) is None
    assert "lost" in (home / "logs" / "hooks.log").read_text(encoding="utf-8")


def _session_start(root, home):
    inp = hookio.parse(json.dumps({"cwd": str(root)}), "sessionStart")
    return changelog.on_session_start(inp, home)


def test_coda_applicata_e_svuotata(project, home, monkeypatch):
    with monkeypatch.context() as m:
        _break_writes(m)
        post(project, "edit", {"path": "a.py"}, home)
        post(project, "create", {"path": "b.py"}, home)
    queue = _cache_queue(home, project)
    assert queue.is_file()
    assert _session_start(project, home) is None
    assert sorted(paths_in_log(project)[1:]) == ["a.py", "b.py"]
    assert not queue.exists()


def test_coda_idempotente(project, home, monkeypatch):
    with monkeypatch.context() as m:
        _break_writes(m)
        post(project, "edit", {"path": "a.py"}, home)
        post(project, "edit", {"path": "a.py"}, home)
    _session_start(project, home)
    queue = _cache_queue(home, project)
    queue.parent.mkdir(parents=True, exist_ok=True)
    queue.write_text(json.dumps({"root": str(project), "path": "a.py", "kind": "modified", "task": "T2"}) + "\n")
    _session_start(project, home)
    assert paths_in_log(project).count("a.py") == 1


def test_coda_resta_se_la_scrittura_fallisce_ancora(project, home, monkeypatch):
    with monkeypatch.context() as m:
        _break_writes(m)
        post(project, "edit", {"path": "a.py"}, home)
        _session_start(project, home)
    assert len(_queue_lines(_cache_queue(home, project))) == 1
    _session_start(project, home)
    assert not _cache_queue(home, project).exists()
    assert "a.py" in paths_in_log(project)


def test_coda_di_altro_progetto_non_applicata(project, home, tmp_path, monkeypatch):
    data = tmp_path / "pd"
    data.mkdir()
    monkeypatch.setenv("COPILOT_PLUGIN_DATA", str(data))
    other = {"root": str(tmp_path / "altro"), "path": "x.py", "kind": "modified", "task": "T2"}
    mine = {"root": str(project), "path": "m.py", "kind": "created", "task": "T2"}
    (data / "changelog-queue.jsonl").write_text("\n".join(json.dumps(i) for i in (other, mine)) + "\nrotta{\n")
    _session_start(project, home)
    assert "m.py" in paths_in_log(project)
    assert "x.py" not in paths_in_log(project)
    assert [i["path"] for i in _queue_lines_tolerant(data / "changelog-queue.jsonl")] == ["x.py"]


def _queue_lines_tolerant(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.startswith("{") and x.endswith("}")]


def test_session_start_con_changelog_off_non_applica(project, home, monkeypatch):
    with monkeypatch.context() as m:
        _break_writes(m)
        post(project, "edit", {"path": "a.py"}, home)
    (home / "config.yaml").write_text("hooks:\n  changelog: false\n", encoding="utf-8")
    _session_start(project, home)
    assert len(rows_of(project)) == 1
    assert _cache_queue(home, project).exists()


def test_dispatch_registrato(project, home):
    from limet2 import hooks as venv_hooks

    payload = {"cwd": str(project), "toolName": "edit", "toolArgs": {"path": "d.py"}, "toolResult": {"resultType": "success"}}
    assert venv_hooks.dispatch("postToolUse", json.dumps(payload).encode(), home) is None
    assert paths_in_log(project)[-1] == "d.py"


# --- TST-20: two hooks (this plugin and LIMET2 previous version) report the same edit -------

def test_tst20_due_hook_stesso_edit_una_sola_riga(project, home):
    absolute = str(project / "src" / "a.py")
    post(project, "edit", {"path": absolute}, home, camel=True)
    post(project, "edit", {"path": absolute}, home, camel=False)
    assert paths_in_log(project).count("src/a.py") == 1
    assert len(rows_of(project)) == 2


def test_tst20_percorso_relativo_e_assoluto_sono_lo_stesso_file(project, home):
    post(project, "edit", {"path": "src/a.py"}, home)
    post(project, "edit", {"path": str(project / "src" / "a.py")}, home)
    assert paths_in_log(project).count("src/a.py") == 1


def test_tst20_ordine_invertito_stesso_risultato(project, home, tmp_path):
    absolute = str(project / "src" / "a.py")
    post(project, "edit", {"path": absolute}, home, camel=False)
    post(project, "edit", {"path": absolute}, home, camel=True)
    assert paths_in_log(project).count("src/a.py") == 1


def test_tst20_file_diversi_restano_due_righe(project, home):
    post(project, "edit", {"path": "src/a.py"}, home)
    post(project, "edit", {"path": "src/b.py"}, home)
    post(project, "edit", {"path": "src/a.py"}, home)
    assert sorted(paths_in_log(project)) == ["src/a.py", "src/b.py", "src/old.py"]