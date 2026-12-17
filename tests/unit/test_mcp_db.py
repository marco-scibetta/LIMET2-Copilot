"""Server ``db`` (T26): DB-01…DB-05 con una connessione finta. PostgreSQL vero in ``integration/test_db_postgres.py``."""

from __future__ import annotations

import datetime as dt
import decimal
import json
import os
import socket
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from limet2 import home as home_mod, registry, secrets as sec
from limet2.mcp import db, rpc

PASSWORD = "p@ss w/rd'1"
SQL_RISERVATO = "SELECT dato_riservato_xyz FROM t"


class ErroreDb(Exception):
    """Like an error of psycopg2: it has ``pgcode`` and ``diag``."""

    def __init__(self, messaggio: str, pgcode: str | None = None, primario: str | None = None):
        super().__init__(messaggio)
        self.pgcode = pgcode
        self.diag = SimpleNamespace(message_primary=primario)


class FinoCursore:
    def __init__(self, connessione):
        self.connessione = connessione
        self.description = None
        self._righe: list = []

    def execute(self, sql):
        self.connessione.esecuzioni.append(sql)
        if sql.startswith("SET LOCAL"):
            return
        if self.connessione.registro.errore_query is not None:
            raise self.connessione.registro.errore_query
        self.description = [(nome,) for nome in self.connessione.registro.colonne]
        self._righe = list(self.connessione.registro.righe)

    def fetchmany(self, n):
        return self._righe[:n]


class FintaConnessione:
    def __init__(self, registro):
        self.registro = registro
        self.sessioni: list[dict] = []
        self.esecuzioni: list[str] = []
        self.chiusa = False

    def set_session(self, **kw):
        self.sessioni.append(kw)

    def cursor(self):
        if self.registro.errore_cursore is not None:
            raise self.registro.errore_cursore
        return FinoCursore(self)

    def close(self):
        self.chiusa = True


class Registro:
    """Records the calls of the server and decides what the database answers."""

    def __init__(self):
        self.chiamate: list[dict] = []
        self.connessioni: list[FintaConnessione] = []
        self.colonne = ["x"]
        self.righe: list = [(1,)]
        self.errore_connessione: Exception | None = None
        self.errore_query: Exception | None = None
        self.errore_cursore: Exception | None = None

    def connetti(self, **parametri):
        self.chiamate.append(parametri)
        if self.errore_connessione is not None:
            raise self.errore_connessione
        connessione = FintaConnessione(self)
        self.connessioni.append(connessione)
        return connessione

    @property
    def sql_eseguita(self) -> list[str]:
        return [e for c in self.connessioni for e in c.esecuzioni if not e.startswith("SET LOCAL")]


class Ambiente:
    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        home_mod.ensure_dirs(home_mod.paths(self.home))
        self.registro = Registro()
        self.righe_log: list[str] = []

    def progetto(self, slug: str = "alfa", db_cfg: dict | None = None, password: str | None = PASSWORD) -> str:
        root = self.tmp / f"root_{slug}"
        root.mkdir()
        voce = {"name": slug, "root": str(root)}
        if db_cfg is not False:
            voce["db"] = {"enabled": True, "host": "db.interno", "port": 5433, "database": "appdb", "user": "lettore"}
            voce["db"].update(db_cfg or {})
        registry.add(self.home, voce)
        if password is not None:
            sec.set(self.home, f"db.{slug}.password", password)
        return slug

    def server(self, cwd=None, environ=None, connect="fake") -> rpc.Server:
        return db.build_server(
            self.home,
            environ={} if environ is None else environ,
            cwd=cwd or self.tmp,
            log=lambda livello, messaggio: self.righe_log.append(f"{livello} {messaggio}"),
            connect=self.registro.connetti if connect == "fake" else connect,
        )


@pytest.fixture(autouse=True)
def isolato(monkeypatch):
    monkeypatch.setattr(sec, "_restrict_to_owner", lambda path: None)
    for nome in list(os.environ):
        if nome.startswith("LIMET2_DB__"):
            monkeypatch.delenv(nome)


@pytest.fixture
def amb(tmp_path):
    return Ambiente(tmp_path)


def chiama(server, argomenti=None, nome="db_query"):
    """``(isError, data)`` of a tool call; the raw response if it is a protocol error."""
    r = server.handle_line(
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": nome, "arguments": argomenti or {}}})
    )
    if "error" in r:
        return r
    risultato = r["result"]
    return risultato["isError"], json.loads(risultato["content"][0]["text"])


def esegui(amb, sql, **kw):
    return chiama(amb.server(), {"sql": sql, "project": "alfa", **kw})


# --- DB-01: input e abilitazione --------------------------------------------------------------


def test_select_semplice(amb):
    amb.progetto()
    errore, dati = esegui(amb, "SELECT 1 AS x")
    assert errore is False
    assert dati == {"project": "alfa", "columns": ["x"], "rows": [[1]], "row_count": 1, "truncated": False, "limit": 100}
    assert amb.registro.sql_eseguita == ["SELECT * FROM (SELECT 1 AS x\n) q LIMIT 101"]


def test_parametri_di_connessione_dal_registry(amb):
    amb.progetto(db_cfg={"sslmode": "require"})
    esegui(amb, "SELECT 1")
    (parametri,) = amb.registro.chiamate
    assert parametri == {
        "host": "db.interno",
        "port": 5433,
        "dbname": "appdb",
        "user": "lettore",
        "password": PASSWORD,
        "sslmode": "require",
        "connect_timeout": 10,
        "application_name": "limet2-copilot",
    }


def test_transazione_di_sola_lettura_e_timeout(amb):
    amb.progetto(db_cfg={"timeout_seconds": 7})
    esegui(amb, "SELECT 1")
    (connessione,) = amb.registro.connessioni
    assert connessione.sessioni == [{"readonly": True}]
    assert connessione.esecuzioni[0] == "SET LOCAL statement_timeout = 7000"
    assert connessione.esecuzioni[1].startswith("SELECT * FROM (")
    assert connessione.chiusa


def test_db_non_abilitato(amb):
    amb.progetto("alfa", db_cfg=False)
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True and "alfa" in dati["error"] and "db.enabled" in dati["error"]
    amb.progetto("beta", db_cfg={"enabled": False})
    errore, dati = chiama(amb.server(), {"sql": "SELECT 1", "project": "beta"})
    assert errore is True and "beta" in dati["error"]
    assert amb.registro.chiamate == []


@pytest.mark.parametrize(
    "campo, assente",
    [("database", False), ("user", False), ("host", False), ("database", True), ("user", True)],
)
def test_campo_mancante(amb, campo, assente):
    amb.progetto(db_cfg=None if assente else {campo: ""})
    if assente:  # the schema default of database and user is empty
        voce = registry.load(amb.home)["alfa"]
        del voce["db"][campo]
        registry.save(amb.home, {"alfa": voce})
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True and f"db.{campo}" in dati["error"]
    assert amb.registro.chiamate == []


def test_valore_non_valido_nel_registry(amb):
    amb.progetto()
    voce = registry.load(amb.home)["alfa"]
    voce["db"]["port"] = "abc"
    registry.save(amb.home, {"alfa": voce})
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True and "db.port" in dati["error"]


def test_pghost_ignorato(amb, monkeypatch):
    amb.progetto()
    for nome, valore in (("PGHOST", "altro"), ("PGPASSWORD", "dall-ambiente"), ("DB_HOST", "altro")):
        monkeypatch.setenv(nome, valore)
    ambiente = {"PGHOST": "altro", "PGPORT": "1", "PGPASSWORD": "dall-ambiente", "DB_USER": "x"}
    errore, _ = chiama(amb.server(environ=ambiente), {"sql": "SELECT 1", "project": "alfa"})
    assert errore is False
    (parametri,) = amb.registro.chiamate
    assert (parametri["host"], parametri["port"], parametri["password"]) == ("db.interno", 5433, PASSWORD)


def test_progetto_dalla_cartella_di_lavoro(amb):
    amb.progetto("alfa")
    amb.progetto("beta", db_cfg={"database": "altrodb"})
    server = amb.server(cwd=amb.tmp / "root_beta")
    errore, dati = chiama(server, {"sql": "SELECT 1"})
    assert errore is False and dati["project"] == "beta"
    assert amb.registro.chiamate[0]["dbname"] == "altrodb"


def test_progetto_sconosciuto(amb):
    amb.progetto()
    errore, dati = chiama(amb.server(), {"sql": "SELECT 1", "project": "zeta"})
    assert errore is True and "zeta" in dati["error"] and "alfa" in dati["error"]


def test_project_non_stringa(amb):
    amb.progetto()
    errore, dati = chiama(amb.server(), {"sql": "SELECT 1", "project": 5})
    assert errore is True and "project" in dati["error"]


# --- DB-02: una istruzione, SELECT ------------------------------------------------------------


@pytest.mark.parametrize(
    "sql, attese",
    [
        ("SELECT ';' AS a", ["SELECT ';' AS a"]),
        ("SELECT 'it''s; ok'", ["SELECT 'it''s; ok'"]),
        ('SELECT ";" FROM "a;b"', ['SELECT ";" FROM "a;b"']),
        ("SELECT $$a;b$$", ["SELECT $$a;b$$"]),
        ("SELECT $tag$a;$$;b$tag$", ["SELECT $tag$a;$$;b$tag$"]),
        ("SELECT /* a; /* annidato; */ b; */ 1", ["SELECT /* a; /* annidato; */ b; */ 1"]),
        ("SELECT 1 -- a;b", ["SELECT 1 -- a;b"]),
        ("SELECT E'a\\';b'", ["SELECT E'a\\';b'"]),
        ("SELECT 1;", ["SELECT 1"]),
        ("SELECT 1; -- fine", ["SELECT 1"]),
        ("SELECT 1; /* fine */  ", ["SELECT 1"]),
        ("SELECT 1; SELECT 2", ["SELECT 1", "SELECT 2"]),
        ("SELECT 'a\\'; DROP TABLE t; --'", ["SELECT 'a\\'", "DROP TABLE t"]),  # \ is literal in a plain string
        ("SELECT a$b$c; SELECT 1", ["SELECT a$b$c", "SELECT 1"]),  # $ inside an identifier
        ("SELECT $1; SELECT 2", ["SELECT $1", "SELECT 2"]),  # a parameter, not a dollar quote
        ("SELECT 1;;", ["SELECT 1", ""]),
        ("; SELECT 1", ["", "SELECT 1"]),
        ("", []),
        ("-- solo commento", []),
    ],
)
def test_split_statements(sql, attese):
    assert db.split_statements(sql) == attese


@pytest.mark.parametrize("sql", ["SELECT 'a", 'SELECT "a', "SELECT /* a", "SELECT $$a", "SELECT $t$a$u$"])
def test_split_statements_non_chiuso(sql):
    with pytest.raises(db.SqlError):
        db.split_statements(sql)


@pytest.mark.parametrize(
    "sql, atteso",
    [
        ("select 1", "SELECT"),
        ("  \n-- c\n /* a /* b */ */ With x AS (SELECT 1) SELECT * FROM x", "WITH"),
        ("values (1)", "VALUES"),
        ("DELETE FROM t", "DELETE"),
        ("(SELECT 1)", ""),
        ("", ""),
        ("/* non chiuso", ""),
    ],
)
def test_first_keyword(sql, atteso):
    assert db.first_keyword(sql) == atteso


def test_punto_e_virgola_in_stringa(amb):
    amb.progetto()
    amb.registro.colonne, amb.registro.righe = ["a"], [(";",)]
    errore, dati = esegui(amb, "SELECT ';' AS a")
    assert errore is False and dati["rows"] == [[";"]]


def test_commento_finale(amb):
    amb.progetto()
    errore, _ = esegui(amb, "SELECT 1; -- fine")
    assert errore is False
    assert amb.registro.sql_eseguita == ["SELECT * FROM (SELECT 1\n) q LIMIT 101"]


@pytest.mark.parametrize("sql", ["SELECT 1; DROP TABLE t", "SELECT 1;;", "; SELECT 1", "SELECT 1; SELECT 2;"])
def test_multi_istruzione_rifiutata(amb, sql):
    amb.progetto()
    errore, dati = esegui(amb, sql)
    assert errore is True and "una sola istruzione" in dati["error"]
    assert amb.registro.chiamate == []


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM t",
        "  /* x */ delete from t",
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET a = 1",
        "DROP TABLE t",
        "TRUNCATE t",
        "SET ROLE x",
        "COPY t TO STDOUT",
        "EXPLAIN SELECT 1",
        "CALL p()",
        "(SELECT 1)",
        "$$SELECT 1$$",
    ],
)
def test_delete_rifiutato(amb, sql):
    amb.progetto()
    errore, dati = esegui(amb, sql)
    assert errore is True and "solo SELECT, WITH, VALUES" in dati["error"]
    assert amb.registro.chiamate == []


@pytest.mark.parametrize("sql", ["select 1", "  -- c\n WITH x AS (SELECT 1) SELECT * FROM x", "/* a */ values (1)"])
def test_parole_ammesse(amb, sql):
    amb.progetto()
    errore, _ = esegui(amb, sql)
    assert errore is False


@pytest.mark.parametrize("sql", ["", "   ", None, 5, ["SELECT 1"], "-- solo commento", "/* x */"])
def test_sql_vuoto(amb, sql):
    amb.progetto()
    errore, dati = chiama(amb.server(), {"sql": sql, "project": "alfa"})
    assert errore is True and "sql obbligatorio" in dati["error"]
    assert amb.registro.chiamate == []


@pytest.mark.parametrize("sql", ["SELECT 'a", "SELECT /* a", 'SELECT "a'])
def test_sql_non_chiuso(amb, sql):
    amb.progetto()
    errore, dati = esegui(amb, sql)
    assert errore is True and "non chiuso" in dati["error"]
    assert amb.registro.chiamate == []


def test_sql_assente(amb):
    amb.progetto()
    errore, dati = chiama(amb.server(), {"project": "alfa"})
    assert errore is True and "sql obbligatorio" in dati["error"]


def test_errore_sql_del_database(amb):
    amb.progetto()
    amb.registro.errore_query = ErroreDb("errore lungo\nLINE 1: SELECT x", "42601", "syntax error at or near x")
    errore, dati = esegui(amb, "SELECT x x x")
    assert errore is True
    assert dati["error"] == "errore SQL (42601): syntax error at or near x"
    assert amb.registro.connessioni[0].chiusa


def test_errore_sola_lettura_del_database(amb):
    amb.progetto()
    amb.registro.errore_query = ErroreDb("cannot execute DELETE in a read-only transaction", "25006")
    errore, dati = esegui(amb, "WITH x AS (DELETE FROM t RETURNING *) SELECT * FROM x")
    assert errore is True and "sola lettura" in dati["error"]


def test_timeout_della_query(amb):
    amb.progetto(db_cfg={"timeout_seconds": 2})
    amb.registro.errore_query = ErroreDb("canceling statement due to statement timeout", "57014")
    errore, dati = esegui(amb, "SELECT pg_sleep(100)")
    assert errore is True and "timeout di 2 s" in dati["error"]
    assert "SET LOCAL statement_timeout = 2000" in amb.registro.connessioni[0].esecuzioni
    amb.registro.errore_query = None
    errore, _ = esegui(amb, "SELECT 1")  # the next call goes on
    assert errore is False


# --- DB-03: password e segreti ----------------------------------------------------------------


def test_password_da_file(amb):
    amb.progetto(password="solo-nel-file")
    esegui(amb, "SELECT 1")
    assert amb.registro.chiamate[0]["password"] == "solo-nel-file"


def test_password_variabile_prevale(amb, monkeypatch):
    amb.progetto(password="nel-file")
    monkeypatch.setenv("LIMET2_DB__ALFA__PASSWORD", "dalla-variabile")
    esegui(amb, "SELECT 1")
    assert amb.registro.chiamate[0]["password"] == "dalla-variabile"


def test_errore_di_connessione_non_riporta_il_messaggio_del_driver(amb):
    amb.progetto()
    amb.registro.errore_connessione = ErroreDb(f'FATAL: password authentication failed (password "{PASSWORD}")')
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True
    assert dati["error"] == (
        "connessione non riuscita: ErroreDb (host db.interno:5433, database appdb, utente lettore)"
    )
    assert PASSWORD not in json.dumps(dati) and "FATAL" not in dati["error"]


@pytest.mark.parametrize("forma", [PASSWORD, quote(PASSWORD, safe=""), quote(PASSWORD, safe="").replace("%20", "+"), repr(PASSWORD)])
def test_errore_redatto(amb, forma):
    amb.progetto()
    amb.registro.errore_query = ErroreDb("x", "42501", f"permesso negato per {forma} e ancora {forma}")
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True
    assert db.REDACTED in dati["error"] and "permesso negato" in dati["error"]
    assert forma not in dati["error"] and PASSWORD not in dati["error"]


def test_redact_forme_e_ordine():
    segreto = "ab c'1"
    testo = f"{segreto} {quote(segreto, safe='')} {repr(segreto)} {segreto}"
    risultato = db.redact(testo, [segreto, "", segreto])
    assert segreto not in risultato and "ab%20c" not in risultato
    assert risultato.count(db.REDACTED) == 4
    assert db.redact("nessun segreto", [segreto]) == "nessun segreto"
    assert db.redact("testo", []) == "testo"


def test_log_senza_password_ne_sql(amb):
    amb.progetto()
    esegui(amb, SQL_RISERVATO)
    amb.registro.errore_query = ErroreDb(f"x {PASSWORD}", "42P01", f"relazione {PASSWORD} inesistente")
    esegui(amb, SQL_RISERVATO)
    amb.registro.errore_query = None
    amb.registro.errore_connessione = ErroreDb(f"autenticazione {PASSWORD}")
    esegui(amb, SQL_RISERVATO)
    log = "\n".join(amb.righe_log)
    assert "db_query project=alfa righe=1" in log
    assert "dato_riservato_xyz" not in log and PASSWORD not in log and "relazione" not in log


def test_log_su_file_senza_password_ne_sql(amb):
    amb.progetto()
    log = rpc.make_logger(home_mod.paths(amb.home).logs, "db")
    server = db.build_server(amb.home, environ={}, cwd=amb.tmp, log=log, connect=amb.registro.connetti)
    chiama(server, {"sql": SQL_RISERVATO, "project": "alfa"})
    contenuto = (home_mod.paths(amb.home).logs / "mcp-db.log").read_text(encoding="utf-8")
    assert "db_query project=alfa" in contenuto
    assert "dato_riservato_xyz" not in contenuto and PASSWORD not in contenuto


def test_nessun_segreto_errore_pulito(amb):
    amb.progetto(password=None)
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True
    assert "password del DB non impostata" in dati["error"] and "LIMET2_DB__ALFA__PASSWORD" in dati["error"]
    assert amb.registro.chiamate == []


def test_eccezione_inattesa_messaggio_generico(amb):
    amb.progetto()
    amb.registro.errore_cursore = RuntimeError(f"guasto con {PASSWORD} e {SQL_RISERVATO}")
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True and dati["error"] == rpc.GENERIC_ERROR
    log = "\n".join(amb.righe_log)
    assert "RuntimeError" in log and PASSWORD not in log and "dato_riservato_xyz" not in log
    assert amb.registro.connessioni[0].chiusa


# --- DB-04: limite di righe e risposta --------------------------------------------------------


def test_limit_tronca(amb):
    amb.progetto()
    amb.registro.righe = [(i,) for i in range(5)]
    errore, dati = esegui(amb, "SELECT generate_series(1,5)", limit=3)
    assert errore is False
    assert dati["rows"] == [[0], [1], [2]] and dati["truncated"] is True
    assert dati["row_count"] == 3 and dati["limit"] == 3
    assert amb.registro.sql_eseguita[0].endswith("LIMIT 4")


def test_limit_esatto_non_tronca(amb):
    amb.progetto()
    amb.registro.righe = [(i,) for i in range(3)]
    _, dati = esegui(amb, "SELECT 1", limit=3)
    assert dati["row_count"] == 3 and dati["truncated"] is False


def test_row_limit_massimo(amb):
    amb.progetto(db_cfg={"row_limit": 10})
    amb.registro.righe = [(i,) for i in range(50)]
    _, dati = esegui(amb, "SELECT 1", limit=1000)
    assert dati["limit"] == 10 and dati["row_count"] == 10 and dati["truncated"] is True
    assert amb.registro.sql_eseguita[0].endswith("LIMIT 11")
    _, dati = esegui(amb, "SELECT 1")
    assert dati["limit"] == 10


def test_json_sicuro():
    from datetime import timezone

    assert db.json_safe(decimal.Decimal("1.50")) == "1.50"
    assert db.json_safe(dt.datetime(2026, 12, 17, 10, 30, tzinfo=timezone.utc)) == "2026-12-17T10:30:00+00:00"
    assert db.json_safe(dt.date(2026, 12, 17)) == "2026-12-17"
    assert db.json_safe(dt.time(10, 30, 5)) == "10:30:05"
    assert db.json_safe(memoryview(b"\x00\xff")) == "\\x00ff"
    assert db.json_safe(b"\x00\xff") == "\\x00ff"
    assert db.json_safe(b"\x01" * 65) == "\\x" + "01" * 64 + db.TRUNCATED
    assert db.json_safe(uuid.UUID(int=1)) == "00000000-0000-0000-0000-000000000001"
    assert db.json_safe(float("nan")) == "NaN"
    assert db.json_safe(float("inf")) == "Infinity" and db.json_safe(float("-inf")) == "-Infinity"
    assert db.json_safe(decimal.Decimal("NaN")) == "NaN"
    assert db.json_safe([1, decimal.Decimal("2"), None, True]) == [1, "2", None, True]
    assert db.json_safe({"a": [decimal.Decimal("1")], 2: "x"}) == {"a": ["1"], "2": "x"}
    assert db.json_safe(dt.timedelta(hours=1)) == "1:00:00"
    assert db.json_safe(1.5) == 1.5 and db.json_safe("é") == "é"
    lungo = db.json_safe("x" * 10_001)
    assert lungo == "x" * 10_000 + db.TRUNCATED
    assert db.json_safe("x" * 10_000) == "x" * 10_000


def test_valori_serializzati_nella_risposta(amb):
    amb.progetto()
    amb.registro.colonne = ["a", "b", "c", "d"]
    amb.registro.righe = [(decimal.Decimal("1.5"), dt.date(2026, 1, 2), memoryview(b"\x00\xff"), float("nan"))]
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is False
    assert dati["rows"] == [["1.5", "2026-01-02", "\\x00ff", "NaN"]]


def test_wrap_commento_a_capo():
    assert db.wrap("SELECT 1 -- c", 5) == "SELECT * FROM (SELECT 1 -- c\n) q LIMIT 6"


def test_colonne_duplicate(amb):
    amb.progetto()
    amb.registro.colonne, amb.registro.righe = ["a", "a"], [(1, 2)]
    _, dati = esegui(amb, "SELECT 1 a, 2 a")
    assert dati["columns"] == ["a", "a"] and dati["rows"] == [[1, 2]]


def test_risultato_vuoto(amb):
    amb.progetto()
    amb.registro.righe = []
    _, dati = esegui(amb, "SELECT 1 WHERE false")
    assert dati["rows"] == [] and dati["row_count"] == 0 and dati["truncated"] is False


@pytest.mark.parametrize("limit", [0, -1, "3", 2.5, True, [1]])
def test_limit_non_valido(amb, limit):
    amb.progetto()
    errore, dati = esegui(amb, "SELECT 1", limit=limit)
    assert errore is True and "limit" in dati["error"]
    assert amb.registro.chiamate == []


# --- DB-05: errori di connessione -------------------------------------------------------------


def test_host_irraggiungibile(amb):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    amb.progetto(db_cfg={"host": "127.0.0.1", "port": porta})
    inizio = time.monotonic()
    errore, dati = chiama(amb.server(connect=None), {"sql": "SELECT 1", "project": "alfa"})
    assert errore is True and time.monotonic() - inizio < 10
    assert dati["error"].startswith("connessione non riuscita: OperationalError (host 127.0.0.1:")
    assert PASSWORD not in dati["error"]


def test_database_inesistente(amb):
    amb.progetto(db_cfg={"database": "nodb"})
    amb.registro.errore_connessione = ErroreDb('FATAL: database "nodb" does not exist')
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is True and "database nodb" in dati["error"] and "FATAL" not in dati["error"]


def test_connessione_non_aperta_non_si_chiude(amb):
    amb.progetto()
    amb.registro.errore_connessione = ErroreDb("x")
    esegui(amb, "SELECT 1")
    assert amb.registro.connessioni == []


def test_chiusura_che_fallisce_non_cambia_il_risultato(amb, monkeypatch):
    amb.progetto()

    def guasta(self):
        raise OSError("chiusura")

    monkeypatch.setattr(FintaConnessione, "close", guasta)
    errore, dati = esegui(amb, "SELECT 1")
    assert errore is False and dati["rows"] == [[1]]


def test_tools_list_un_tool(amb, monkeypatch):
    monkeypatch.setitem(sys.modules, "psycopg2", None)  # the module is missing
    server = db.build_server(amb.home, environ={}, cwd=amb.tmp)
    r = server.handle_line(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}))
    assert r["result"]["serverInfo"]["name"] == "limet2-db"
    r = server.handle_line(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
    (tool,) = r["result"]["tools"]
    assert tool["name"] == "db_query" and tool["inputSchema"]["required"] == ["sql"]
    amb.progetto()
    errore, dati = chiama(server, {"sql": "SELECT 1", "project": "alfa"})
    assert errore is True and "psycopg2" in dati["error"]


def test_nessuna_scrittura_nella_home(amb):
    amb.progetto()

    def albero():
        return sorted((str(p.relative_to(amb.home)), p.stat().st_size) for p in amb.home.rglob("*") if p.is_file())

    prima = albero()
    esegui(amb, "SELECT 1")
    esegui(amb, "DELETE FROM t")
    assert albero() == prima


# --- main -------------------------------------------------------------------------------------


def test_main_senza_home(monkeypatch, capsys):
    def senza(*a, **k):
        raise home_mod.HomeError("LIMET2_HOME non valido")

    monkeypatch.setattr(home_mod, "resolve", senza)
    assert db.main() == 2
    assert "LIMET2_HOME non valido" in capsys.readouterr().err


def test_main_serve_su_stdio(amb, monkeypatch):
    monkeypatch.setattr(home_mod, "resolve", lambda *a, **k: amb.home)
    visti = {}

    def finto(server):
        visti["nomi"] = list(server.tools)
        return 0

    monkeypatch.setattr(rpc, "serve_stdio", finto)
    assert db.main() == 0
    assert visti["nomi"] == ["db_query"]
