"""Lazy start of the managed Qdrant (T21: U76…U81, CS-05, DC-07). A fake ``qdrant_ctl`` is injected."""

import json
import os
import socket
from types import SimpleNamespace

import pytest

from limet2 import home as home_mod
from limet2 import qdrant, qdrant_ctl

VERSIONE = "9.9.9"
NOME_BINARIO = "qdrant.exe" if os.name == "nt" else "qdrant"


class FakeCtl:
    """Stands in for ``qdrant_ctl``: records the calls and decides what they return."""

    def __init__(self, fake_qdrant, state=qdrant_ctl.FERMO, ready=False):
        self.fake = fake_qdrant
        self.state = state
        self.ready = ready
        self.status_calls: list[tuple] = []
        self.start_calls: list[dict] = []
        self.start_errors: list[Exception] = []
        self.start_sets_ready = True

    def status(self, qdir, url, managed=True):
        self.status_calls.append((qdir, url, managed))
        return qdrant_ctl.QdrantStatus(self.state, url, ready=self.ready)

    def start(self, qdir, binary, config, url, **kw):
        self.start_calls.append({"qdir": qdir, "binary": binary, "config": config, "url": url, **kw})
        if self.start_errors:
            error = self.start_errors.pop(0)
            if isinstance(error, tuple):  # (error, sets ready first): another session won the race
                self.fake.ready = True
                error = error[0]
            raise error
        if self.start_sets_ready:
            self.fake.ready = True
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=1, ready=True)


@pytest.fixture(autouse=True)
def senza_memoria():
    qdrant.forget()
    yield
    qdrant.forget()


@pytest.fixture
def ambiente(limet2_home_tmp, tmp_path, fake_qdrant):
    paths = home_mod.paths(limet2_home_tmp)
    lock = tmp_path / "qdrant.lock"
    lock.write_text(json.dumps({"version": VERSIONE, "assets": {}}), encoding="utf-8")
    binario = paths.qdrant_version_dir(VERSIONE) / NOME_BINARIO
    binario.parent.mkdir(parents=True)
    binario.write_bytes(b"")
    fake_qdrant.ready = False
    config = {"infra.qdrant.managed": True, "infra.qdrant.url": fake_qdrant.url}
    return SimpleNamespace(
        home=limet2_home_tmp, paths=paths, lock=lock, binario=binario, config=config, fake=fake_qdrant
    )


def esegui(amb, ctl, **kw):
    qdrant.ensure_running(amb.home, amb.config, lock_path=amb.lock, ctl=ctl, wait=kw.pop("wait", 0.3), **kw)


def test_fermo_managed_avvia(ambiente):
    ctl = FakeCtl(ambiente.fake)
    qdrant.ensure_running(ambiente.home, ambiente.config, lock_path=ambiente.lock, ctl=ctl)
    assert len(ctl.start_calls) == 1
    chiamata = ctl.start_calls[0]
    assert chiamata["binary"] == ambiente.binario
    assert chiamata["config"] == ambiente.paths.qdrant_config
    assert chiamata["qdir"] == ambiente.paths.qdrant
    assert chiamata["timeout"] == 10.0  # DC-07
    assert chiamata["log_path"] == ambiente.paths.logs / "qdrant.log"
    assert qdrant.ready(ambiente.fake.url)


def test_gia_attivo_non_avvia(ambiente):
    ctl = FakeCtl(ambiente.fake, state=qdrant_ctl.ATTIVO, ready=True)
    esegui(ambiente, ctl)
    assert ctl.start_calls == []
    esegui(ambiente, ctl)  # remembered: no second check
    assert len(ctl.status_calls) == 1


def test_dopo_un_errore_di_connessione_si_ricontrolla_una_volta(ambiente):
    ctl = FakeCtl(ambiente.fake, state=qdrant_ctl.ATTIVO, ready=True)
    esegui(ambiente, ctl)
    esegui(ambiente, ctl, force=True)
    assert len(ctl.status_calls) == 2


def test_managed_no_non_avvia(ambiente):
    ambiente.config["infra.qdrant.managed"] = False
    ctl = FakeCtl(ambiente.fake)
    with pytest.raises(qdrant.QdrantError) as e:
        esegui(ambiente, ctl)
    assert "non risponde" in str(e.value) and ambiente.fake.url in str(e.value)
    assert "infra.qdrant.url" in str(e.value)
    assert ctl.start_calls == [] and ctl.status_calls == []


def test_managed_no_con_servizio_pronto(ambiente):
    ambiente.config["infra.qdrant.managed"] = False
    ambiente.fake.ready = True
    ctl = FakeCtl(ambiente.fake)
    esegui(ambiente, ctl)
    assert ctl.start_calls == []


def test_porta_estranea(ambiente):
    ctl = FakeCtl(ambiente.fake, state=qdrant_ctl.ESTRANEO)
    with pytest.raises(qdrant.QdrantError) as e:
        esegui(ambiente, ctl)
    assert "non risponde" in str(e.value)
    assert ctl.start_calls == []


def test_porta_estranea_che_e_un_qdrant_pronto_si_usa(ambiente):
    ambiente.fake.ready = True
    ctl = FakeCtl(ambiente.fake, state=qdrant_ctl.ESTRANEO)
    esegui(ambiente, ctl)
    assert ctl.start_calls == []


def test_binario_mancante(ambiente):
    ambiente.binario.unlink()
    ctl = FakeCtl(ambiente.fake)
    with pytest.raises(qdrant.QdrantError) as e:
        esegui(ambiente, ctl)
    assert "setup" in str(e.value)
    assert ctl.start_calls == []


def test_lock_illeggibile(ambiente):
    ambiente.lock.write_text("{", encoding="utf-8")
    with pytest.raises(qdrant.QdrantError) as e:
        esegui(ambiente, FakeCtl(ambiente.fake))
    assert "setup" in str(e.value)


def test_riprova_dopo_errore(ambiente):
    ctl = FakeCtl(ambiente.fake)
    ctl.start_errors = [qdrant_ctl.QdrantCtlError("Qdrant si è fermato subito (codice 1)")]
    with pytest.raises(qdrant.QdrantError) as e:
        esegui(ambiente, ctl)
    assert str(ambiente.paths.logs / "qdrant.log") in str(e.value)
    assert "fermato subito" in str(e.value)
    esegui(ambiente, ctl)  # the failure was not remembered
    assert len(ctl.start_calls) == 2


def test_gara_tra_due_sessioni(ambiente):
    """The loser's start fails, but the winner's process answers /readyz: no error."""
    ctl = FakeCtl(ambiente.fake)
    ctl.start_errors = [(qdrant_ctl.QdrantCtlError("Qdrant si è fermato subito"),)]
    esegui(ambiente, ctl)
    assert len(ctl.start_calls) == 1


def test_attivo_ma_non_pronto_attende_tramite_start(ambiente):
    ctl = FakeCtl(ambiente.fake, state=qdrant_ctl.ATTIVO, ready=False)
    esegui(ambiente, ctl)
    assert len(ctl.start_calls) == 1


def test_avvio_reale_con_qdrant_ctl_su_porta_estranea(ambiente):
    """With the real ``qdrant_ctl`` a foreign process on the port is neither reused nor stopped."""
    with socket.socket() as occupante:
        occupante.bind(("127.0.0.1", 0))
        occupante.listen()
        ambiente.config["infra.qdrant.url"] = f"http://127.0.0.1:{occupante.getsockname()[1]}"
        with pytest.raises(qdrant.QdrantError) as e:
            qdrant.ensure_running(ambiente.home, ambiente.config, lock_path=ambiente.lock, wait=0.3)
    assert "non risponde" in str(e.value)
    assert not ambiente.paths.qdrant_pid.exists()
