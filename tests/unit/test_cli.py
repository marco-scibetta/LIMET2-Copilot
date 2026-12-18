"""T48: limet.py trampoline and cli (CL-01; U391-U400)."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import cli, home as home_mod, launcher, registry

SCRIPT = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "scripts" / "limet.py"
TASKS = "# Elenco task — X\n\n| # | Titolo | Stato |\n|---|---|---|\n| T1 | Uno | pending |\n"


@pytest.fixture
def world(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "pro getto è"
    folder = root / "limet" / "changes" / "0001-x"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text(TASKS, encoding="utf-8")
    (root / "src").mkdir()
    slug = registry.add(home, {"name": "demo", "root": str(root)})
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return {"home": home, "root": root, "slug": slug, "elsewhere": elsewhere, "tmp": tmp_path}


def limet(world, *args, cwd=None, home=True, isolated=True):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME")}
    env["LIMET2_HOME"] = str(world["home"] if home else world["tmp"] / "no-home")
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable, "-S", str(SCRIPT), *args] if isolated else [sys.executable, str(SCRIPT), *args]
    return subprocess.run(cmd, cwd=cwd or world["elsewhere"], env=env, capture_output=True, text=True, encoding="utf-8")


def test_u391_il_trampolino_gira_con_la_sola_libreria_standard(world):
    result = limet(world, "status", cwd=world["root"])  # python -S: no site-packages at all
    assert result.returncode == 0, result.stderr
    assert "Cycle 0001-x" in result.stdout


def test_u392_venv_mancante_messaggio_con_il_comando_del_setup_ed_exit_2(world):
    result = limet(world, "doctor", cwd=world["root"])
    assert result.returncode == 2
    assert "setup.py" in result.stderr and "ambiente non installato" in result.stderr
    assert not (world["home"] / "venv").exists()


def test_u392b_home_non_valida_per_un_comando_con_venv_exit_2(world):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME")}
    env["LIMET2_HOME"] = "relativo/non/ammesso"
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [sys.executable, "-S", str(SCRIPT), "doctor"],
        cwd=world["root"], env=env, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 2
    assert "relativo" in result.stderr


def test_u393_json_e_un_solo_oggetto(world):
    result = limet(world, "status", "--json", cwd=world["root"])
    data = json.loads(result.stdout)
    assert result.returncode == 0 and data["latest"] == "0001-x" and data["cycles"][0]["total"] == 1


def test_u394_sottocomando_sconosciuto_o_mancante_exit_2_help_exit_0(world):
    unknown = limet(world, "frobnicate")
    assert unknown.returncode == 2 and "unknown command" in unknown.stderr and "run-tests" in unknown.stderr
    assert limet(world).returncode == 2
    assert limet(world, "status", "--bogus", cwd=world["root"]).returncode == 2
    helped = limet(world, "--help")
    assert helped.returncode == 0 and "commands:" in helped.stdout


def test_u395_progetto_da_slug_da_qualunque_cartella_e_slug_sconosciuto(world):
    result = limet(world, "status", "--json", "--project", world["slug"])
    assert result.returncode == 0 and json.loads(result.stdout)["root"] == str(world["root"])
    assert json.loads(limet(world, "status", f"--project={world['slug']}", "--json").stdout)["latest"] == "0001-x"
    bad = limet(world, "status", "--project", "nope")
    assert bad.returncode == 2 and "nope" in bad.stderr and world["slug"] in bad.stderr
    missing = limet(world, "status", "--project")
    assert missing.returncode == 2 and "needs a slug" in missing.stderr


def test_u396_progetto_dalla_cartella_corrente_anche_da_una_sottocartella(world):
    result = limet(world, "status", "--json", cwd=world["root"] / "src")
    assert json.loads(result.stdout)["root"] == str(world["root"])
    nowhere = limet(world, "status", "--json", cwd=world["elsewhere"])
    assert json.loads(nowhere.stdout)["cycles"] == []


def test_u397_run_tests_esegue_dalla_radice_propaga_l_exit_e_rispetta_il_doppio_trattino(world):
    code = "import os,sys;print(os.getcwd());print(sys.argv[1:]);sys.exit(3)"
    result = limet(world, "run-tests", "--project", world["slug"], "--", sys.executable, "-c", code, "--project", "x")
    assert result.returncode == 3
    assert (world["root"] / "limet" / "changes" / "0001-x" / "TEST_EXECUTION.md").is_file()
    log = list((world["root"] / "limet" / ".test-logs").glob("*"))
    assert log and str(world["root"]) in log[0].read_text(encoding="utf-8")
    assert "['--project', 'x']" in log[0].read_text(encoding="utf-8")


def test_u398_pr_scrive_nel_progetto_scelto_e_non_altrove(world):
    result = limet(world, "pr", "--project", world["slug"], "--lang", "en")
    assert result.returncode == 0, result.stderr
    assert (world["root"] / "limet" / "changes" / "0001-x" / "PR_DESCRIPTION.md").is_file()
    assert not list(world["elsewhere"].rglob("PR_DESCRIPTION.md"))
    again = limet(world, "pr", "--project", world["slug"], "--lang", "en")
    assert again.returncode == 1 and "--force" in again.stderr


def test_u399_comandi_con_venv_usano_python_del_venv_e_propagano_l_exit(world, tmp_path):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "uv.lock").write_text("lock", encoding="utf-8")
    paths = home_mod.paths(world["home"])
    python = launcher.venv_python(paths)
    python.parent.mkdir(parents=True)
    python.write_text("", encoding="utf-8")
    paths.venv_marker.write_text(json.dumps({"uv_lock_sha256": hashlib.sha256(b"lock").hexdigest()}), encoding="utf-8")
    seen = {}

    def runner(cmd, env):
        seen.update(cmd=cmd, env=env)
        return 1

    old = os.environ.get("LIMET2_HOME")
    os.environ["LIMET2_HOME"] = str(world["home"])
    try:
        code = cli.run_in_venv("doctor", ["--json", "--project", "demo"], plugin, runner)
    finally:
        os.environ.pop("LIMET2_HOME") if old is None else os.environ.__setitem__("LIMET2_HOME", old)
    assert code == 1
    assert seen["cmd"] == [str(python), "-m", "limet2.cli", "doctor", "--json", "--project", "demo"]
    assert seen["env"]["PYTHONPATH"] == str(plugin / "lib")


def test_u400_cli_in_processo_nessun_percorso_relativo_e_doctor_nel_venv(world, monkeypatch, capsys):
    monkeypatch.setenv("LIMET2_HOME", str(world["home"]))
    monkeypatch.chdir(world["elsewhere"])
    assert cli.main(["status", "--project", world["slug"]]) == 0
    assert "Cycle 0001-x" in capsys.readouterr().out
    called = {}
    monkeypatch.setattr(cli, "run_in_venv", lambda command, args, plugin_root=None, runner=None: called.update(c=command, a=list(args)) or 7)
    assert cli.trampoline(["doctor", "--json"]) == 7 and called == {"c": "doctor", "a": ["--json"]}
    assert cli.trampoline(["status", "--project", world["slug"]]) == 0
