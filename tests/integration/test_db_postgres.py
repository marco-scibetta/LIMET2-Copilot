"""I05: the ``db`` server on a real PostgreSQL (marker ``postgres``). It only touches its own ``l2c_t_*`` table."""

from __future__ import annotations

import json
import os
import time
import uuid
from urllib.parse import quote, unquote, urlparse

import pytest

from limet2 import home as home_mod, registry, secrets as sec
from limet2.mcp import db

pytestmark = pytest.mark.postgres


@pytest.fixture
def url():
    return urlparse(os.environ["LIMET2_TEST_POSTGRES_URL"])


@pytest.fixture
def tabella(url):
    """A table created with a writer connection; dropped at the end."""
    import psycopg2

    nome = f"l2c_t_{uuid.uuid4().hex[:8]}"
    scrittore = psycopg2.connect(
        host=url.hostname, port=url.port, dbname=url.path.lstrip("/"), user=unquote(url.username), password=unquote(url.password)
    )
    scrittore.autocommit = True
    with scrittore.cursor() as c:
        c.execute(f"CREATE TABLE {nome} (id int PRIMARY KEY, nome text, importo numeric, quando timestamptz)")
        c.execute(
            f"INSERT INTO {nome} VALUES (1, 'uno', 1.50, '2024-01-02 03:04:05+00'), (2, 'due', NULL, NULL), (3, 'tre', 3, NULL)"
        )
    try:
        yield nome, scrittore
    finally:
        with scrittore.cursor() as c:
            c.execute(f"DROP TABLE IF EXISTS {nome}")
        scrittore.close()


@pytest.fixture
def server(tmp_path, url, monkeypatch):
    monkeypatch.setattr(sec, "_restrict_to_owner", lambda path: None)
    home = tmp_path / "home"
    home_mod.ensure_dirs(home_mod.paths(home))
    root = tmp_path / "root"
    root.mkdir()
    registry.add(
        home,
        {
            "name": "pg",
            "root": str(root),
            "db": {
                "enabled": True,
                "host": url.hostname,
                "port": url.port,
                "database": url.path.lstrip("/"),
                "user": unquote(url.username),
                "timeout_seconds": 2,
            },
        },
    )
    sec.set(home, "db.pg.password", unquote(url.password))
    righe_log: list[str] = []
    srv = db.build_server(home, environ={}, cwd=tmp_path, log=lambda livello, m: righe_log.append(m))
    srv.righe_log = righe_log
    srv.home = home
    return srv


def chiama(server, sql, **extra):
    r = server.handle_line(
        json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "db_query", "arguments": {"sql": sql, "project": "pg", **extra}}}
        )
    )["result"]
    return r["isError"], json.loads(r["content"][0]["text"])


def test_select_vero_con_tipi(server, tabella):
    nome, _ = tabella
    errore, dati = chiama(server, f"SELECT id, nome, importo, quando FROM {nome} ORDER BY id")
    assert errore is False
    assert dati["columns"] == ["id", "nome", "importo", "quando"]
    assert dati["rows"][0] == [1, "uno", "1.50", "2024-01-02T03:04:05+00:00"]
    assert dati["rows"][1] == [2, "due", None, None]
    assert dati["row_count"] == 3 and dati["truncated"] is False


def test_limite_e_troncamento(server, tabella):
    nome, _ = tabella
    errore, dati = chiama(server, f"SELECT id FROM {nome} ORDER BY id", limit=2)
    assert errore is False and dati["row_count"] == 2 and dati["truncated"] is True and dati["rows"] == [[1], [2]]


def test_punto_e_virgola_finale_e_commento(server):
    errore, dati = chiama(server, "SELECT 1 AS a; -- fine")
    assert errore is False and dati["rows"] == [[1]]


def test_cte_values_e_colonne_duplicate(server):
    errore, dati = chiama(server, "WITH t AS (SELECT 1 AS x) SELECT x FROM t")
    assert errore is False and dati["rows"] == [[1]]
    errore, dati = chiama(server, "VALUES (1, 'a'), (2, 'b')")
    assert errore is False and dati["rows"] == [[1, "a"], [2, "b"]]
    errore, dati = chiama(server, "SELECT 1 a, 2 a")
    assert errore is False and dati["columns"] == ["a", "a"] and dati["rows"] == [[1, 2]]


def test_cte_con_delete_e_rifiutata_e_il_dato_resta(server, tabella):
    nome, scrittore = tabella
    errore, dati = chiama(server, f"WITH d AS (DELETE FROM {nome} WHERE id = 1 RETURNING id) SELECT * FROM d")
    assert errore is True and "errore SQL" in dati["error"]
    with scrittore.cursor() as c:
        c.execute(f"SELECT count(*) FROM {nome}")
        assert c.fetchone()[0] == 3


def test_funzione_che_scrive_e_rifiutata(server, tabella):
    nome, scrittore = tabella
    with scrittore.cursor() as c:
        c.execute(f"CREATE FUNCTION {nome}_f() RETURNS int LANGUAGE sql AS $$ INSERT INTO {nome} VALUES (99, 'x', 0, NULL) RETURNING 99 $$")
    try:
        errore, dati = chiama(server, f"SELECT {nome}_f()")
        assert errore is True and "sola lettura" in dati["error"].lower()
        with scrittore.cursor() as c:
            c.execute(f"SELECT count(*) FROM {nome} WHERE id = 99")
            assert c.fetchone()[0] == 0
    finally:
        with scrittore.cursor() as c:
            c.execute(f"DROP FUNCTION IF EXISTS {nome}_f()")


def test_timeout_interrompe_la_query_e_il_server_continua(server):
    inizio = time.monotonic()
    errore, dati = chiama(server, "SELECT pg_sleep(30)")
    assert errore is True and "timeout di 2 s" in dati["error"]
    assert time.monotonic() - inizio < 10
    errore, dati = chiama(server, "SELECT 1")
    assert errore is False and dati["rows"] == [[1]]


def test_errore_sql_senza_dati_riservati(server):
    errore, dati = chiama(server, "SELECT * FROM tabella_che_non_esiste_l2c")
    assert errore is True and "42P01" in dati["error"] and "tabella_che_non_esiste_l2c" in dati["error"]


@pytest.mark.parametrize("codifica", [lambda p: p, lambda p: quote(p, safe="")])
def test_autenticazione_errata_senza_password(server, url, codifica):
    segreto = "pw_sbagliata/1@x"
    sec.set(server.home, "db.pg.password", segreto)
    errore, dati = chiama(server, "SELECT 1")
    assert errore is True and dati["error"].startswith("connessione non riuscita")
    assert segreto not in dati["error"] and codifica(segreto) not in dati["error"]
    assert all(segreto not in riga for riga in server.righe_log)
