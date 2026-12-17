"""Secrets tests (CD-05; DEC-24; OPT-41; TST-25; DC-04; DC-08)."""

import os
import stat
import subprocess
from pathlib import Path

import pytest

from limet2 import secrets as sec

KEY = "db.my_app.password"
ENV = "LIMET2_DB__MY_APP__PASSWORD"
VALORE = "Prova!123 #é: \"x\""
WINDOWS = os.name == "nt"


@pytest.fixture(autouse=True)
def senza_variabili(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith("LIMET2_"):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    cartella = tmp_path / "dati l2c è"  # spaces and a non-ASCII character (TST-22)
    cartella.mkdir()
    return cartella


def file_segreti(home: Path) -> Path:
    return home / "secrets.yaml"


def residui(home: Path) -> list[str]:
    return [p.name for p in home.iterdir() if p.name.endswith(".tmp")]


def test_set_poi_status_senza_valore(home):
    sec.set(home, KEY, VALORE)
    stato = sec.status(home)[KEY]
    assert stato.is_set and stato.origin == "file" and stato.updated
    assert VALORE not in repr(stato) and VALORE not in str(sec.status(home))


def test_file_nasce_al_primo_set(home):
    assert not file_segreti(home).exists()
    assert sec.status(home) == {}  # reading never creates the file
    assert not file_segreti(home).exists()
    sec.set(home, KEY, VALORE)
    assert file_segreti(home).exists()


def test_home_inesistente_viene_creata(tmp_path):
    nuova = tmp_path / "non" / "ancora"
    sec.set(nuova, KEY, VALORE)
    assert (nuova / "secrets.yaml").exists()


def test_valore_riletto_identico(home):
    sec.set(home, KEY, VALORE)
    assert sec.resolve_for_runtime(home, KEY) == VALORE


@pytest.mark.skipif(WINDOWS, reason="POSIX permissions")
def test_permessi_0600_posix(home):
    sec.set(home, KEY, VALORE)
    sec.set(home, KEY, VALORE + "2")  # the rename of the second write keeps them
    assert stat.S_IMODE(file_segreti(home).stat().st_mode) == 0o600


@pytest.mark.skipif(not WINDOWS, reason="Windows ACL")
def test_acl_solo_utente_windows(home):
    sec.set(home, KEY, VALORE)
    sec.set(home, KEY, VALORE + "2")  # the rename of the second write keeps the ACL
    run = subprocess.run(
        ["icacls", str(file_segreti(home))], capture_output=True, text=True, encoding="oem", errors="replace"
    )
    utente = subprocess.run(["whoami"], capture_output=True, text=True, encoding="oem").stdout.strip()
    assert run.stdout.count(":(") == 1
    assert utente.casefold() in run.stdout.casefold()
    assert "(I)" not in run.stdout  # nothing inherited


def test_restrizione_applicata_prima_della_scrittura(home, monkeypatch):
    visto = {}
    originale = sec._restrict_to_owner

    def spia(path):
        visto["size"] = Path(path).stat().st_size
        originale(path)

    monkeypatch.setattr(sec, "_restrict_to_owner", spia)
    sec.set(home, KEY, VALORE)
    assert visto["size"] == 0  # empty when the permissions are set


@pytest.mark.parametrize("maschera", ["", "   ", "****", "*", "••••", "*•*", "  ***  "])
def test_maschera_rifiutata(home, maschera):
    sec.set(home, KEY, VALORE)
    prima = file_segreti(home).read_bytes()
    with pytest.raises(sec.SecretError) as e:
        sec.set(home, KEY, maschera)
    if "•" in maschera:
        assert "•" not in str(e.value)  # the rejected text is not echoed
    assert file_segreti(home).read_bytes() == prima
    assert sec.resolve_for_runtime(home, KEY) == VALORE


def test_valore_non_stringa_rifiutato(home):
    with pytest.raises(sec.SecretError):
        sec.set(home, KEY, 1234)  # type: ignore[arg-type]
    assert not file_segreti(home).exists()


@pytest.mark.parametrize("chiave", ["", "password", "DB.my_app.password", "db..password", "db.my app.password", "db.a/b.x"])
def test_chiave_non_valida(home, chiave):
    with pytest.raises(sec.SecretError):
        sec.set(home, chiave, VALORE)
    assert not file_segreti(home).exists()


def test_acl_fallita_nessuna_scrittura(home, monkeypatch):
    def rifiuta(path):
        raise sec.SecretError("permessi non applicabili")

    monkeypatch.setattr(sec, "_restrict_to_owner", rifiuta)
    with pytest.raises(sec.SecretError):
        sec.set(home, KEY, VALORE)
    assert not file_segreti(home).exists()
    assert residui(home) == []
    assert all(VALORE.encode() not in p.read_bytes() for p in home.iterdir() if p.is_file())


def test_acl_fallita_lascia_il_file_precedente(home, monkeypatch):
    sec.set(home, KEY, VALORE)
    prima = file_segreti(home).read_bytes()
    monkeypatch.setattr(sec, "_restrict_to_owner", lambda p: (_ for _ in ()).throw(sec.SecretError("no")))
    with pytest.raises(sec.SecretError):
        sec.set(home, KEY, "Nuovo!456")
    assert file_segreti(home).read_bytes() == prima
    assert residui(home) == []


@pytest.mark.skipif(not WINDOWS, reason="icacls")
@pytest.mark.parametrize("caso", ["errore", "due_voci", "nessuna_voce"])
def test_icacls_fallisce_o_non_verificato(home, monkeypatch, caso):
    reale = subprocess.run

    def finto(args, **kw):
        if args[0] != "icacls":
            return reale(args, **kw)
        if caso == "errore":
            return subprocess.CompletedProcess(args, 5, "", "Accesso negato")
        if "/inheritance:r" in args:
            return subprocess.CompletedProcess(args, 0, "ok", "")
        if caso == "nessuna_voce":
            return subprocess.CompletedProcess(args, 0, f"file {utente}\n", "")
        return subprocess.CompletedProcess(args, 0, f"file {utente}:(F)\n Everyone:(R)\n", "")

    utente = reale(["whoami"], capture_output=True, text=True, encoding="oem").stdout.strip()
    monkeypatch.setattr(sec.subprocess, "run", finto)
    with pytest.raises(sec.SecretError) as errore:
        sec.set(home, KEY, VALORE)
    if caso == "due_voci":
        assert "voci: 2" in str(errore.value) and "Everyone:(R)" in str(errore.value)
    assert not file_segreti(home).exists()
    assert residui(home) == []


@pytest.mark.skipif(not WINDOWS, reason="icacls")
def test_voci_extra_del_token_vengono_rimosse(home, monkeypatch):
    # Elevated runners leave SYSTEM, Administrators and OWNER RIGHTS on the file next to the user.
    reale = subprocess.run
    utente = reale(["whoami"], capture_output=True, text=True, encoding="oem").stdout.strip()
    voci = [utente, "NT AUTHORITY\\SYSTEM", "BUILTIN\\Administrators", "OWNER RIGHTS"]
    rimosse = []

    def finto(args, **kw):
        if args[0] != "icacls":
            return reale(args, **kw)
        if "/remove:g" in args:
            voci.remove(args[-1])
            rimosse.append(args[-1])
            return subprocess.CompletedProcess(args, 0, "ok", "")
        if "/inheritance:r" in args:
            return subprocess.CompletedProcess(args, 0, "ok", "")
        righe = [f"{args[1]} {voci[0]}:(F)"] + [f" {voce}:(F)" for voce in voci[1:]]
        return subprocess.CompletedProcess(args, 0, "\n".join(righe) + "\n", "")

    monkeypatch.setattr(sec.subprocess, "run", finto)
    sec.set(home, KEY, VALORE)
    assert rimosse == ["NT AUTHORITY\\SYSTEM", "BUILTIN\\Administrators", "OWNER RIGHTS"]
    assert file_segreti(home).exists()


@pytest.mark.skipif(WINDOWS, reason="POSIX permissions")
def test_chmod_fallito_posix(home, monkeypatch):
    def nega(path, mode):
        raise PermissionError("no")

    monkeypatch.setattr(sec.os, "chmod", nega)
    with pytest.raises(sec.SecretError):
        sec.set(home, KEY, VALORE)
    assert not file_segreti(home).exists()


def test_scrittura_interrotta_prima_della_rinomina(home, monkeypatch):
    sec.set(home, KEY, VALORE)
    prima = file_segreti(home).read_bytes()

    def rotto(src, dst):
        raise OSError("disco pieno")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", rotto)
        with pytest.raises(sec.SecretError) as e:
            sec.set(home, KEY, "Nuovo!456")
    assert "Nuovo!456" not in str(e.value)
    assert file_segreti(home).read_bytes() == prima
    assert residui(home) == []


def test_variabile_prevale_sul_file(home, monkeypatch):
    sec.set(home, KEY, VALORE)
    monkeypatch.setenv(ENV, "dalla-variabile")
    assert sec.resolve_for_runtime(home, KEY) == "dalla-variabile"
    stato = sec.status(home)[KEY]
    assert stato.origin == "env" and stato.updated  # the file entry is still reported
    assert "dalla-variabile" not in repr(stato)


def test_variabile_senza_file(home, monkeypatch):
    monkeypatch.setenv(ENV, "solo-env")
    assert sec.resolve_for_runtime(home, KEY) == "solo-env"
    stato = sec.status(home, [KEY])[KEY]
    assert stato.is_set and stato.origin == "env" and stato.updated is None
    assert not file_segreti(home).exists()


def test_variabile_vuota_ignorata(home, monkeypatch):
    sec.set(home, KEY, VALORE)
    monkeypatch.setenv(ENV, "")
    assert sec.resolve_for_runtime(home, KEY) == VALORE
    assert sec.status(home)[KEY].origin == "file"


def test_chiave_mai_impostata(home):
    stato = sec.status(home, [KEY])[KEY]
    assert not stato.is_set and stato.origin is None and stato.updated is None
    assert sec.resolve_for_runtime(home, KEY) is None


def test_remove(home):
    sec.set(home, KEY, VALORE)
    sec.set(home, "vcs.my_app.token", "ghp_x")
    assert sec.remove(home, KEY) is True
    assert sec.remove(home, KEY) is False
    assert sec.resolve_for_runtime(home, KEY) is None
    assert sec.resolve_for_runtime(home, "vcs.my_app.token") == "ghp_x"


def test_remove_ultimo_lascia_file_valido(home):
    sec.set(home, KEY, VALORE)
    sec.remove(home, KEY)
    assert sec.status(home) == {}


def test_set_conserva_le_altre_chiavi(home):
    sec.set(home, "db.a.password", "uno1!")
    sec.set(home, "db.b.password", "due2!")
    sec.set(home, "db.a.password", "tre3!")
    assert sec.resolve_for_runtime(home, "db.a.password") == "tre3!"
    assert sec.resolve_for_runtime(home, "db.b.password") == "due2!"
    assert list(sec.status(home)) == ["db.a.password", "db.b.password"]


def test_chiavi_di_progetto():
    assert sec.project_keys("my_app") == ("db.my_app.password", "vcs.my_app.token")


@pytest.mark.parametrize(
    "contenuto",
    [
        "db.my_app.password: [unclosed " + VALORE + "\n",
        "- " + VALORE + "\n",
        "db.my_app.password: " + VALORE.replace('"', "") + "\n",  # entry is not a mapping
        "db.my_app.password:\n  value: 12\n",
    ],
)
def test_file_malformato_errore_senza_valore(home, contenuto):
    file_segreti(home).write_text(contenuto, encoding="utf-8")
    with pytest.raises(sec.SecretError) as e:
        sec.status(home)
    assert "Prova!123" not in str(e.value) and "Prova!123" not in repr(e.value)
    assert e.value.__cause__ is None and (e.value.__context__ is None or e.value.__suppress_context__)  # the parser text can quote the file
    with pytest.raises(sec.SecretError):
        sec.set(home, "db.altra.password", "Altro!789")
    assert file_segreti(home).read_text(encoding="utf-8") == contenuto  # never overwritten


def test_segreto_assente_da_log_e_messaggi(home, tmp_path, capsys, caplog):
    segreto = "Zx9!Segretissimo#77"
    sec.set(home, KEY, segreto)
    messaggi = []
    for azione in (
        lambda: sec.set(home, KEY, "****"),
        lambda: sec.set(home, "Chiave Storta", segreto),
    ):
        with pytest.raises(sec.SecretError) as e:
            azione()
        messaggi += [str(e.value), repr(e.value)]
    assert all(segreto not in m for m in messaggi)
    assert segreto not in str(sec.status(home))
    out = capsys.readouterr()
    assert segreto not in out.out + out.err + caplog.text
    # The value is only in secrets.yaml.
    for p in home.rglob("*"):
        if p.is_file() and p.name != "secrets.yaml":
            assert segreto.encode() not in p.read_bytes()
    assert segreto.encode() in file_segreti(home).read_bytes()
