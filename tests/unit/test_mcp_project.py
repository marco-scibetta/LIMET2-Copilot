"""Project resolution tests (ML-06; BUG-33; TECN 9.11)."""

import ast
import sys
from pathlib import Path

import pytest

from limet2.mcp import project as proj
from limet2.mcp.project import ProjectError, resolve

LIB = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "lib" / "limet2"


def registro(*radici: tuple[str, Path]) -> dict:
    return {slug: {"name": slug, "root": str(root)} for slug, root in radici}


@pytest.fixture
def base(tmp_path) -> Path:
    return tmp_path / "progetti è"  # spaces and a non-ASCII character (TST-22)


def test_cwd_sotto_root(base):
    reg = registro(("a", base / "a"))
    assert resolve(reg, None, {}, base / "a" / "src" / "x") == "a"
    assert resolve(reg, None, {}, base / "a") == "a"


def test_copilot_session_cwd_prevale(base):
    reg = registro(("a", base / "a"), ("b", base / "b"))
    env = {"COPILOT_SESSION_CWD": str(base / "b")}
    assert resolve(reg, None, env, base / "a") == "b"


def test_copilot_project_dir_se_manca_la_sessione(base):
    reg = registro(("a", base / "a"), ("b", base / "b"))
    assert resolve(reg, None, {"COPILOT_PROJECT_DIR": str(base / "b")}, base / "a") == "b"
    env = {"COPILOT_SESSION_CWD": str(base / "a"), "COPILOT_PROJECT_DIR": str(base / "b")}
    assert resolve(reg, None, env, base) == "a"


def test_variabile_vuota_ignorata(base):
    reg = registro(("a", base / "a"))
    env = {"COPILOT_SESSION_CWD": "  ", "COPILOT_PROJECT_DIR": ""}
    assert resolve(reg, None, env, base / "a") == "a"


def test_sessione_senza_progetto_non_ripiega_sulla_cwd(base):
    reg = registro(("a", base / "a"))
    env = {"COPILOT_SESSION_CWD": str(base / "altrove")}
    with pytest.raises(ProjectError, match="nessun progetto registrato per"):
        resolve(reg, None, env, base / "a")


def test_root_piu_lunga_vince(base):
    reg = registro(("p", base / "p"), ("a", base / "p" / "a"))
    assert resolve(reg, None, {}, base / "p" / "a" / "x") == "a"
    assert resolve(reg, None, {}, base / "p" / "altro") == "p"


@pytest.mark.skipif(sys.platform != "win32", reason="case is significant on POSIX")
def test_maiuscole_windows(base):
    reg = registro(("a", base / "A"))
    assert resolve(reg, None, {}, str(base / "a" / "src").swapcase()) == "a"


def test_parametro_esplicito(base):
    reg = registro(("a", base / "a"), ("b", base / "b"))
    env = {"COPILOT_SESSION_CWD": str(base / "b")}
    assert resolve(reg, "a", env, base / "b") == "a"
    assert resolve(reg, "a", {}, base / "fuori") == "a"


def test_slug_sconosciuto_elenca(base):
    reg = registro(("b", base / "b"), ("a", base / "a"))
    with pytest.raises(ProjectError) as e:
        resolve(reg, "zzz", {}, base / "a")
    assert "zzz" in str(e.value) and "a, b" in str(e.value)


def test_bug_33_nessun_ripiego_sul_nome(base):
    # A project named like the current folder, but with another root, is not chosen.
    reg = registro(("cartella", base / "altra root"))
    with pytest.raises(ProjectError) as e:
        resolve(reg, None, {}, base / "cartella")
    assert "nessun progetto registrato per" in str(e.value)
    assert "cartella" in str(e.value) and "project" in str(e.value)


def test_confronto_per_componenti(base):
    reg = registro(("a", base / "a"))
    with pytest.raises(ProjectError):
        resolve(reg, None, {}, base / "a-altro")
    with pytest.raises(ProjectError):
        resolve(reg, None, {}, base / "ab" / "x")


def test_registry_vuoto():
    for esplicito in (None, "a"):
        with pytest.raises(ProjectError) as e:
            resolve({}, esplicito, {}, Path.cwd())
        if esplicito is None:
            assert "projects add" in str(e.value)


def test_stessa_root_e_ambiguita(base):
    reg = registro(("a", base / "x"), ("b", base / "x"))
    with pytest.raises(ProjectError, match="a, b"):
        resolve(reg, None, {}, base / "x" / "src")


def test_voce_senza_root_si_salta(base):
    reg = {"rotto": {"name": "rotto"}, "a": {"name": "a", "root": str(base / "a")}}
    assert resolve(reg, None, {}, base / "a") == "a"


def test_percorsi_relativi_e_punti(base, monkeypatch, tmp_path):
    reg = registro(("a", tmp_path / "a"))
    (tmp_path / "a" / "src").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "a" / "src")
    assert resolve(reg, None, {}, Path(".")) == "a"
    assert resolve(reg, None, {}, tmp_path / "a" / "src" / ".." / "src") == "a"


def test_candidates_ordine():
    env = {"COPILOT_SESSION_CWD": "s", "COPILOT_PROJECT_DIR": "p"}
    assert [str(c) for c in proj.candidates(env, "c")] == ["s", "p", "c"]
    assert [str(c) for c in proj.candidates({}, "c")] == ["c"]


def test_solo_libreria_standard():
    # The module must load in an interpreter without yaml (no venv): see ML-06.
    tree = ast.parse((LIB / "mcp" / "project.py").read_text(encoding="utf-8"))
    radici = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            radici |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            radici.add(node.module.split(".")[0])
    assert radici <= set(sys.stdlib_module_names) | {"__future__"}
