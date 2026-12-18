"""Project registry tests (CD-06; DEC-14; MAP-24; BUG-24)."""

import ast
import json
import sys
from pathlib import Path

import pytest

from limet2 import registry as reg

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "plugins" / "limet2-copilot" / "lib" / "limet2"


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    cartella = tmp_path / "dati l2c è"  # spaces and a non-ASCII character (TST-22)
    cartella.mkdir()
    return cartella


@pytest.fixture
def radice(tmp_path) -> Path:
    cartella = tmp_path / "app uno"
    (cartella / "docs").mkdir(parents=True)
    return cartella


def progetto(radice: Path, nome: str = "My App", **extra) -> dict:
    return {"name": nome, "root": str(radice), "docs": ["docs"], **extra}


def test_vuoto_al_primo_uso(home):
    assert reg.load(home) == {}
    assert not (home / "projects.json").exists()  # reading never writes


def test_nessuna_importazione(home, tmp_path):
    # Registries of other installations (LIMET2, CEREBRO) sit around: none is read.
    for decoy in (tmp_path / "projects.json", tmp_path / "mcp" / "projects.json"):
        decoy.parent.mkdir(exist_ok=True)
        decoy.write_text('{"vecchio": {"name": "Vecchio", "root": "C:\\\\x"}}', encoding="utf-8")
    assert reg.load(home) == {}


def test_solo_libreria_standard():
    for nome in ("home.py", "fsutil.py", "registry.py", "config_schema.py"):
        albero = ast.parse((LIB / nome).read_text(encoding="utf-8"))
        for nodo in ast.walk(albero):
            if isinstance(nodo, ast.Import):
                moduli = [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0:
                moduli = [nodo.module]
            else:
                continue
            for modulo in moduli:
                radice = modulo.split(".")[0]
                assert radice in sys.stdlib_module_names or radice == "limet2", f"{nome} importa {modulo}"


def test_aggiunta_e_formato_file(home, radice):
    slug = reg.add(home, progetto(radice, graphify=True))
    assert slug == "my_app"
    atteso = {"my_app": {"name": "My App", "root": str(radice), "docs": ["docs"], "graphify": True}}
    assert json.loads((home / "projects.json").read_text(encoding="utf-8")) == atteso
    assert reg.load(home) == atteso
    assert sorted(f.name for f in home.iterdir()) == ["projects.json"]  # no temporary files


def test_malformato_non_sovrascritto(home, radice):
    rotto = home / "projects.json"
    rotto.write_text('{"a": {"name": ', encoding="utf-8")
    prima = rotto.read_bytes()
    with pytest.raises(reg.RegistryError, match=r"projects\.json:1"):
        reg.load(home)
    with pytest.raises(reg.RegistryError):
        reg.add(home, progetto(radice))
    with pytest.raises(reg.RegistryError):
        reg.save(home, {})
    assert rotto.read_bytes() == prima


@pytest.mark.parametrize("contenuto", ["[]", '{"a": 1}', "null"])
def test_radice_non_valida(home, contenuto):
    (home / "projects.json").write_text(contenuto, encoding="utf-8")
    with pytest.raises(reg.RegistryError, match="slug → progetto"):
        reg.load(home)


def test_slug_duplicato(home, radice):
    reg.add(home, progetto(radice, "My App"))
    with pytest.raises(reg.RegistryError, match="slug duplicato: my_app"):
        reg.add(home, progetto(radice, "my-app"))
    assert list(reg.load(home)) == ["my_app"]


@pytest.mark.parametrize(
    ("nome", "slug"),
    [("My App 2", "my_app_2"), ("  --Foo__Bar!! ", "foo_bar"), ("Città Uno", "citt_uno"), ("CSI-COSMO", "csi_cosmo")],
)
def test_slugify(nome, slug):
    assert reg.slugify(nome) == slug


@pytest.mark.parametrize("nome", ["", "---", "è"])
def test_slugify_nome_non_valido(nome):
    with pytest.raises(reg.RegistryError, match="nome progetto non valido"):
        reg.slugify(nome)


def test_campi_obbligatori_e_percorsi(home, radice, tmp_path):
    with pytest.raises(reg.RegistryError, match="root: campo obbligatorio"):
        reg.add(home, {"name": "X"})
    with pytest.raises(reg.RegistryError, match="name: campo obbligatorio"):
        reg.add(home, {"root": str(radice)})
    with pytest.raises(reg.RegistryError, match="root:"):
        reg.add(home, progetto(tmp_path / "non-esiste"))
    with pytest.raises(reg.RegistryError, match="root:"):
        reg.add(home, progetto(radice) | {"root": "relativo"})
    with pytest.raises(reg.RegistryError, match="docs: manuale non esiste"):
        reg.add(home, progetto(radice, docs=["manuale"]))
    assert reg.load(home) == {}


def test_chiavi_sconosciute_e_segreti_rifiutati(home, radice):
    with pytest.raises(reg.RegistryError, match="slug: chiave sconosciuta"):
        reg.add(home, progetto(radice, slug="altro"))
    with pytest.raises(reg.RegistryError, match="inventata: chiave sconosciuta"):
        reg.add(home, progetto(radice, inventata=1))
    with pytest.raises(reg.RegistryError, match=r"db\.password: un segreto non va in projects\.json"):
        reg.add(home, progetto(radice, db={"password": "L2C-SEGRETO-0001"}))
    with pytest.raises(reg.RegistryError, match=r"vcs\.token: un segreto"):
        reg.add(home, progetto(radice, vcs={"token": "L2C-SEGRETO-0002"}))
    assert not (home / "projects.json").exists()


def test_valori_non_validi_rifiutati(home, radice):
    with pytest.raises(reg.RegistryError, match="db.port"):
        reg.add(home, progetto(radice, db={"port": 70000}))
    with pytest.raises(reg.RegistryError, match="vcs.mode"):
        reg.add(home, progetto(radice, vcs={"mode": "admin"}))
    with pytest.raises(reg.RegistryError, match="graphify"):
        reg.add(home, progetto(radice, graphify="si"))
    # Per-project infrastructure override uses the global infra rules.
    with pytest.raises(reg.RegistryError, match="infra.qdrant.url"):
        reg.add(home, progetto(radice, infra={"qdrant": {"url": "ftp://x"}}))


def test_vcs_spento_per_default(home, radice):
    reg.add(home, progetto(radice))
    assert "vcs" not in reg.load(home)["my_app"]  # opt-in: nothing is stored unless the user asks


def test_analyze_bool_con_default_falso(home, radice, tmp_path):
    """U470-U473: ``analyze`` is a CFG-03 bool, default false, and near-miss values or keys are refused."""
    from limet2.config_schema import PROJECT_SCHEMA

    chiave = PROJECT_SCHEMA["analyze"]
    assert (chiave.cfg_id, chiave.type, chiave.default_value()) == ("CFG-03", "bool", False)
    altra = tmp_path / "app due"
    (altra / "docs").mkdir(parents=True)
    reg.add(home, progetto(radice, analyze=True))
    reg.add(home, progetto(altra, "Due", analyze=False))
    assert reg.load(home)["my_app"]["analyze"] is True
    assert reg.load(home)["due"]["analyze"] is False
    for valore in ("si", 1, "true", None):
        with pytest.raises(reg.RegistryError, match="analyze"):
            reg.add(home, progetto(radice, "Tre", analyze=valore))
    with pytest.raises(reg.RegistryError, match="analyse: chiave sconosciuta"):
        reg.add(home, progetto(radice, "Tre", analyse=True))
    assert sorted(reg.load(home)) == ["due", "my_app"]


def test_collegamenti_e_rimozione(home, radice, tmp_path):
    altra = tmp_path / "app due"
    (altra / "docs").mkdir(parents=True)
    reg.add(home, progetto(radice, "Uno"))
    with pytest.raises(reg.RegistryError, match="linked"):
        reg.add(home, progetto(altra, "Due", linked=["inesistente"]))
    reg.add(home, progetto(altra, "Due", linked=["uno"]))
    assert reg.load(home)["due"]["linked"] == ["uno"]

    reg.remove(home, "uno")
    assert list(reg.load(home)) == ["due"]
    assert reg.load(home)["due"]["linked"] == []
    with pytest.raises(reg.RegistryError, match="progetto sconosciuto: uno"):
        reg.remove(home, "uno")
