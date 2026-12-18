"""T47: pr, the offline PR description (CL-05; U381-U390)."""

import socket

import pytest

from limet2 import pr

TASK_LIST = """# Elenco task — Dark mode

## Metadati

- Issue: #42 dark mode nel pannello

## Tabella task

| # | Titolo | Stato |
|---|--------|-------|
| T1 | Tema scuro | done |
| T2 | Persistenza | done |
| T3 | Icone | in_progress |

## Decisioni

- Il tema si salva in localStorage.

## Registro modifiche

| Task | Percorso | Tipo | Cosa è cambiato | Perché | Verifica |
|------|----------|------|-----------------|--------|----------|
| T1 | src/theme.py | created | Tema scuro | richiesta | U1 |
| T1 | src/theme.py | modified | Ritocco | rifinitura | U1 |
| T2 | src/store.py | created | Salva a\\|b | persistenza | U2 |
"""
PLAN = """# Piano — Dark mode

## 1. Obiettivo

Offrire un tema scuro agli utenti notturni.

## 4. Domande contestuali aperte

- Serve il tema automatico? (aperta)
"""
EXECUTION = """# Esecuzione test

Test outcome: OK 12 passed

## Conclusione

Tutto verde.
"""


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / "limet" / "changes" / "0001-dark"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text(TASK_LIST, encoding="utf-8")
    (folder / "PLAN.md").write_text(PLAN, encoding="utf-8")
    (folder / "TEST_EXECUTION.md").write_text(EXECUTION, encoding="utf-8")
    return tmp_path


def run(root, *args):
    return pr.main(list(args), cwd=root)


def output(root):
    return (root / "limet" / "changes" / "0001-dark" / "PR_DESCRIPTION.md").read_text(encoding="utf-8")


def section(text, heading):
    body = text.split(f"## {heading}\n", 1)[1]
    return body.split("\n## ", 1)[0].strip()


def test_u381_tutte_le_sezioni_con_il_contenuto_dei_documenti(root):
    assert run(root, "--lang", "en") == 0
    text = output(root)
    assert text.startswith("# Dark mode\n")
    assert "2/3 tasks done" in section(text, "Summary")
    assert section(text, "Motivation") == "Offrire un tema scuro agli utenti notturni."
    assert "- T3 Icone (in_progress)" in section(text, "Changes per task")
    assert section(text, "Linked issue") == "#42 dark mode nel pannello"
    assert "Test outcome: OK" in section(text, "Tests") and "Tutto verde." in section(text, "Tests")
    decisions = section(text, "Decisions and open points")
    assert "localStorage" in decisions and "tema automatico" in decisions
    assert "Task not finished: T3 Icone (in_progress)" in decisions


def test_u382_file_toccati_senza_duplicati_e_con_pipe_protette(root):
    run(root, "--lang", "en")
    table = section(output(root), "Files touched").splitlines()
    assert table[0] == "| Task | Path | Type | What changed |"
    assert sum("src/theme.py" in row for row in table) == 1
    assert any("Salva a\\|b" in row for row in table)


def test_u383_documenti_mancanti_diventano_non_presente(tmp_path):
    folder = tmp_path / "limet" / "changes" / "0002-vuoto"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text("# Elenco task — Vuoto\n", encoding="utf-8")
    assert pr.main(["--lang", "it"], cwd=tmp_path) == 0
    text = (folder / "PR_DESCRIPTION.md").read_text(encoding="utf-8")
    for heading in ("Sintesi", "Motivazione", "Modifiche per task", "File toccati", "Test", "Decisioni e punti aperti", "Issue collegata"):
        assert section(text, heading) == "_non presente_", heading


def test_u384_lingua_it_e_en_usano_le_etichette_giuste(root):
    run(root, "--lang", "it")
    it = output(root)
    run(root, "--lang", "en", "--force")
    en = output(root)
    assert "## Motivazione" in it and "## Motivation" not in it
    assert "## Motivation" in en and "## Motivazione" not in en


def test_u385_lingua_dalla_configurazione_e_default_it(root, monkeypatch):
    monkeypatch.setattr(pr, "_read_language", lambda: "en")
    run(root)
    assert "## Motivation" in output(root)
    from limet2 import home

    monkeypatch.undo()
    monkeypatch.setattr(home, "resolve", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert pr._read_language() == "it"


def test_u386_nessuna_chiamata_di_rete(root, monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    assert run(root, "--lang", "en") == 0


def test_u387_non_sovrascrive_senza_force(root, capsys):
    assert run(root, "--lang", "en") == 0
    target = root / "limet" / "changes" / "0001-dark" / "PR_DESCRIPTION.md"
    target.write_text("MIO", encoding="utf-8")
    assert run(root, "--lang", "en") == 1
    assert target.read_text(encoding="utf-8") == "MIO"
    assert "--force" in capsys.readouterr().err
    assert run(root, "--lang", "en", "--force") == 0
    assert target.read_text(encoding="utf-8") != "MIO"


def test_u388_ciclo_assente_o_sconosciuto_e_errore_senza_file(tmp_path_factory, root, capsys):
    bare = tmp_path_factory.mktemp("bare")
    assert pr.main([], cwd=bare) == 1
    assert "no active cycle" in capsys.readouterr().err
    assert run(root, "--cycle", "9999-nope") == 1
    assert "9999-nope" in capsys.readouterr().err
    assert not (root / "limet" / "changes" / "0001-dark" / "PR_DESCRIPTION.md").exists()


def test_u389_sceglie_il_ciclo_indicato_e_scrive_solo_quel_file(root):
    other = root / "limet" / "changes" / "0002-altro"
    other.mkdir()
    (other / "TASK_LIST.md").write_text("# Elenco task — Altro\n", encoding="utf-8")
    before = {p for p in root.rglob("*") if p.is_file()}
    assert run(root, "--cycle", "0001-dark", "--lang", "en") == 0
    created = {p for p in root.rglob("*") if p.is_file()} - before
    assert created == {root / "limet" / "changes" / "0001-dark" / "PR_DESCRIPTION.md"}


def test_u390b_riga_di_registro_incompleta_non_entra_nella_tabella(root):
    folder = root / "limet" / "changes" / "0001-dark"
    (folder / "TASK_LIST.md").write_text(TASK_LIST + "| T9 | solo-due-celle |\n", encoding="utf-8")
    assert run(root, "--lang", "en") == 0
    assert "solo-due-celle" not in output(root)


def test_u390_argomenti_non_validi_exit_2_e_sottocartella(root, tmp_path):
    assert run(root, "--lang", "fr") == 2
    inside = root / "src" / "deep"
    inside.mkdir(parents=True)
    assert pr.main(["--lang", "en"], cwd=inside) == 0
