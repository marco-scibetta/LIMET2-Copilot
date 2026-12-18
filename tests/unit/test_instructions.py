"""Tests of the instruction blocks (CL-10; T49, U401…U412)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import cli, instructions, registry
from limet2.instructions import END, START, InstructionsError, apply, render_block, write

SCRIPT = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "scripts" / "limet.py"


@pytest.fixture
def world(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "pro getto è"
    root.mkdir()
    slug = registry.add(home, {"name": "demo", "root": str(root)})
    return {"home": home, "root": root, "slug": slug, "elsewhere": tmp_path}


def limet(world, *args, cwd=None):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME")}
    env["LIMET2_HOME"] = str(world["home"])
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-S", str(SCRIPT), *args],
        cwd=cwd or world["elsewhere"], env=env, capture_output=True, text=True, encoding="utf-8",
    )


def test_u401_il_blocco_e_tra_marcatori_e_nomina_i_tool_mcp():
    block = render_block("demo")
    assert block.startswith(START) and block.endswith(END)
    assert block.count(START) == 1 and block.count(END) == 1
    assert "cerebro_search" in block and "project=demo" in block and "graphify" in block


@pytest.mark.parametrize("vietato", ["query_qdrant", "mcp__cerebro__", "Launcher", "graphify query", "graphify explain"])
def test_u402_il_blocco_non_contiene_comandi_o_nomi_obsoleti(vietato):
    assert vietato not in render_block("demo")


def test_u403_il_blocco_non_contiene_percorsi_assoluti_ne_script():
    block = render_block("demo")
    assert not re.search(r"[A-Za-z]:[\\/]", block)
    assert not re.search(r"(^|[\s`(])/(home|usr|opt|etc|Users|var)/", block)
    assert ".py" not in block and ".sh" not in block and "~" not in block


def test_u404_il_blocco_contiene_le_regole_r1_r9_in_ordine():
    block = render_block("demo")
    ids = re.findall(r"\*\*(R\d)\*\*", block)
    assert ids == [f"R{n}" for n in range(1, 10)]


def test_u405_file_inesistente_viene_creato_con_il_solo_blocco(tmp_path):
    path, changed = write(tmp_path, "demo", "copilot")
    assert changed and path == tmp_path / ".github" / "copilot-instructions.md"
    assert path.read_text(encoding="utf-8") == render_block("demo") + "\n"


def test_u406_il_resto_del_file_resta_intatto_prima_e_dopo(tmp_path):
    path = tmp_path / "AGENTS.md"
    before = "# Mio\n\nRegola mia\n"
    after = "\n## Dopo\nAltro testo\n"
    path.write_text(before + START + "\nvecchio\n" + END + "\n" + after, encoding="utf-8")
    write(tmp_path, "demo", "agents")
    text = path.read_text(encoding="utf-8")
    assert text.startswith(before) and text.endswith(END + "\n" + after)
    assert "vecchio" not in text


def test_u407_senza_blocco_il_testo_esistente_e_conservato_e_il_blocco_aggiunto(tmp_path):
    path = tmp_path / "AGENTS.md"
    path.write_text("# Mio\nTesto", encoding="utf-8")
    write(tmp_path, "demo", "agents")
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Mio\nTesto\n\n" + START) and text.endswith(END + "\n")


def test_u408_rilanciato_non_duplica_e_non_riscrive(tmp_path):
    path = tmp_path / "AGENTS.md"
    path.write_text("# Mio\n", encoding="utf-8")
    write(tmp_path, "demo", "agents")
    first = path.read_bytes()
    _, changed = write(tmp_path, "demo", "agents")
    assert not changed and path.read_bytes() == first
    assert path.read_text(encoding="utf-8").count(START) == 1


def test_u409_cambiando_progetto_il_blocco_e_aggiornato_non_aggiunto(tmp_path):
    write(tmp_path, "uno", "agents")
    write(tmp_path, "due", "agents")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert text.count(START) == 1 and "project=due" in text and "project=uno" not in text


def test_u410_i_due_target_scrivono_file_diversi(tmp_path):
    a, _ = write(tmp_path, "demo", "copilot")
    b, _ = write(tmp_path, "demo", "agents")
    assert a.name == "copilot-instructions.md" and a.parent.name == ".github"
    assert b == tmp_path / "AGENTS.md"
    with pytest.raises(InstructionsError, match="unknown target"):
        write(tmp_path, "demo", "claude")


def test_u411_marcatori_incoerenti_non_toccano_il_file(tmp_path):
    path = tmp_path / "AGENTS.md"
    for broken in (START + "\nx\n", END + "\n", START + END + START + END, END + "\n" + START):
        path.write_text(broken, encoding="utf-8")
        with pytest.raises(InstructionsError):
            write(tmp_path, "demo", "agents")
        assert path.read_text(encoding="utf-8") == broken


def test_u412_gli_a_capo_crlf_del_file_sono_rispettati():
    old = "# Mio\r\n\r\nTesto\r\n"
    new = apply(old, render_block("demo"))
    assert "\r\n" in new and not re.search(r"(?<!\r)\n", new)
    again = apply(new, render_block("demo"))
    assert again == new


def test_u412b_via_trampolino_da_qualunque_cartella_con_slug_e_percorso_con_spazi(world):
    result = limet(world, "instructions", "--project", world["slug"], "--target", "agents")
    assert result.returncode == 0, result.stderr
    text = (world["root"] / "AGENTS.md").read_text(encoding="utf-8")
    assert f"project={world['slug']}" in text
    assert not list(world["elsewhere"].glob("AGENTS.md"))


def test_u412c_progetto_dalla_cartella_corrente(world):
    result = limet(world, "instructions", "--target=copilot", cwd=world["root"])
    assert result.returncode == 0, result.stderr
    assert (world["root"] / ".github" / "copilot-instructions.md").exists()


def test_u412d_uso_errato_exit_2_senza_scrivere(world):
    for args in (["--target", "claude"], [], ["--target"], ["--target", "agents", "--zz"]):
        result = limet(world, "instructions", "--project", world["slug"], *args)
        assert result.returncode == 2, args
    assert not (world["root"] / "AGENTS.md").exists()


def test_u412e_file_con_marcatori_rotti_exit_1(world):
    (world["root"] / "AGENTS.md").write_text(START + "\n", encoding="utf-8")
    result = limet(world, "instructions", "--project", world["slug"], "--target", "agents")
    assert result.returncode == 1 and "marker" in result.stderr


def test_u412f_progetto_sconosciuto_exit_2(world):
    result = limet(world, "instructions", "--project", "nessuno", "--target", "agents")
    assert result.returncode == 2 and "nessuno" in result.stderr


def test_u412g_e_un_comando_locale_del_cli():
    assert "instructions" in cli.LOCAL_COMMANDS and "instructions" not in cli.VENV_COMMANDS
    assert instructions.TARGETS.keys() == {"copilot", "agents"}
