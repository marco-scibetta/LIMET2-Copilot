"""MCP server ``db``: read-only SQL on the PostgreSQL of the project (DB-01…DB-05).

One tool, ``db_query``. The real defence is the read-only transaction; the tokenizer only
gives clear messages and stops the obvious cases (one statement, SELECT/WITH/VALUES). The
password comes from ``limet2.secrets`` and never appears in a response, in a message or in
the log (RF-20). The text of the SQL is never logged either: it may contain data.
"""

from __future__ import annotations

import datetime as dt
import decimal
import math
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import quote, quote_plus

from limet2 import home as home_mod, registry, secrets as secrets_mod
from limet2.config import env_name
from limet2.config_schema import PROJECT_SCHEMA, check_value, flatten
from limet2.mcp import project as project_mod
from limet2.mcp import rpc

SERVER_NAME = "limet2-db"
LOG_NAME = "db"
CONNECT_TIMEOUT = 10
APPLICATION_NAME = "limet2-copilot"
ALLOWED_KEYWORDS = ("SELECT", "WITH", "VALUES")
REDACTED = "[segreto rimosso]"
TRUNCATED = "…[troncato]"
MAX_TEXT = 10_000
MAX_BYTES = 64
MAX_ERROR = 500

QUERY_SCHEMA = {
    "type": "object",
    "properties": {
        "sql": {
            "type": "string",
            "minLength": 1,
            "description": "Una sola istruzione SELECT, WITH o VALUES (sola lettura).",
        },
        "project": {"type": "string", "description": "Slug del progetto (facoltativo: si ricava dalla cartella di lavoro)."},
        "limit": {
            "type": "integer",
            "minimum": 1,
            "description": "Numero massimo di righe (non oltre db.row_limit del progetto).",
        },
    },
    "required": ["sql"],
}

_DOLLAR_TAG = re.compile(r"\$(?:[^\W\d]\w*)?\$")
_LINE_END = re.compile(r"[\r\n]")
_WORD = re.compile(r"[A-Za-z]+")


class SqlError(ValueError):
    """The text of the SQL cannot be split into statements."""


# -- tokenizer (DB-02) -------------------------------------------------------------------


def _is_ident(ch: str) -> bool:
    return ch.isalnum() or ch in "_$"


def _line_comment_end(sql: str, i: int) -> int:
    found = _LINE_END.search(sql, i)
    return len(sql) if found is None else found.start()


def _block_comment_end(sql: str, i: int) -> int:
    """Index after the matching ``*/`` of the (nestable) comment opened at ``i``; -1 if not closed."""
    depth = 0
    n = len(sql)
    while i < n:
        if sql.startswith("/*", i):
            depth += 1
            i += 2
        elif sql.startswith("*/", i):
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    return -1


def _quoted_end(sql: str, i: int, quote_char: str, backslash: bool = False) -> int:
    """Index after the literal opened at ``i`` (a doubled quote is an escaped one)."""
    n = len(sql)
    j = i + 1
    while j < n:
        ch = sql[j]
        if backslash and ch == "\\":
            j += 2
        elif ch == quote_char:
            if sql.startswith(quote_char, j + 1):
                j += 2
            else:
                return j + 1
        else:
            j += 1
    raise SqlError("SQL non valido: stringa o identificatore non chiuso")


def _escape_string(sql: str, i: int) -> bool:
    """True if the quote at ``i`` opens an ``E'…'`` string, the only kind where ``\\`` escapes."""
    return i > 0 and sql[i - 1] in "eE" and (i < 2 or not _is_ident(sql[i - 2]))


def split_statements(sql: str) -> list[str]:
    """Split ``sql`` at the ``;`` that are outside strings, identifiers, comments and dollar quotes.

    Whitespace and comments after the last ``;`` are dropped. An empty statement between two
    ``;`` (or before the first) stays in the list as an empty string, so it counts as a second one.
    """
    statements: list[str] = []
    n = len(sql)
    start = 0
    i = 0
    significant = False
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
        elif sql.startswith("--", i):
            i = _line_comment_end(sql, i)
        elif sql.startswith("/*", i):
            end = _block_comment_end(sql, i)
            if end < 0:
                raise SqlError("SQL non valido: commento /* non chiuso")
            i = end
        elif ch == ";":
            statements.append(sql[start:i].strip() if significant else "")
            start = i + 1
            significant = False
            i += 1
        else:
            significant = True
            if ch == "'":
                i = _quoted_end(sql, i, "'", backslash=_escape_string(sql, i))
            elif ch == '"':
                i = _quoted_end(sql, i, '"')
            elif ch == "$" and not (i > 0 and _is_ident(sql[i - 1])) and (opening := _DOLLAR_TAG.match(sql, i)):
                tag = opening.group(0)
                close = sql.find(tag, i + len(tag))
                if close < 0:
                    raise SqlError("SQL non valido: stringa tra dollari non chiusa")
                i = close + len(tag)
            else:
                i += 1
    if significant:
        statements.append(sql[start:].strip())
    return statements


def first_keyword(sql: str) -> str:
    """First word of the statement, in capitals, after spaces and comments; empty if there is none."""
    i = 0
    n = len(sql)
    while i < n:
        if sql[i].isspace():
            i += 1
        elif sql.startswith("--", i):
            i = _line_comment_end(sql, i)
        elif sql.startswith("/*", i):
            i = _block_comment_end(sql, i)
            if i < 0:
                return ""
        else:
            break
    found = _WORD.match(sql, i)
    return found.group(0).upper() if found else ""


def wrap(sql: str, limit: int) -> str:
    """Put the statement in a sub-select that reads ``limit + 1`` rows.

    The new line before ``)`` keeps a final ``--`` comment from swallowing the parenthesis.
    """
    return f"SELECT * FROM ({sql}\n) q LIMIT {limit + 1}"


def check_statement(sql: Any) -> str:
    """The single statement to run, or ``ToolError``."""
    if not isinstance(sql, str) or not sql.strip():
        raise rpc.ToolError("sql obbligatorio: serve una istruzione SELECT, WITH o VALUES")
    try:
        statements = split_statements(sql)
    except SqlError as e:
        raise rpc.ToolError(str(e)) from None
    if not statements:
        raise rpc.ToolError("sql obbligatorio: il testo contiene solo commenti")
    if len(statements) > 1:
        raise rpc.ToolError(f"una sola istruzione per chiamata: ne ho trovate {len(statements)}")
    if first_keyword(statements[0]) not in ALLOWED_KEYWORDS:
        raise rpc.ToolError("solo SELECT, WITH, VALUES sono ammessi (sola lettura)")
    return statements[0]


# -- values and secrets ------------------------------------------------------------------


def _text(value: str) -> str:
    return value if len(value) <= MAX_TEXT else value[:MAX_TEXT] + TRUNCATED


def json_safe(value: Any) -> Any:
    """A value that ``json.dumps`` writes without loss of meaning (DB-04)."""
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        return "\\x" + raw[:MAX_BYTES].hex() + (TRUNCATED if len(raw) > MAX_BYTES else "")
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, Mapping):
        return {str(k): json_safe(v) for k, v in value.items()}
    return _text(str(value))


def redact(text: str, secrets: list[str] | tuple[str, ...]) -> str:
    """Replace every secret, in the forms a driver or a repr may print it, with a fixed text (DB-03)."""
    forms: set[str] = set()
    for secret in secrets:
        if not secret:
            continue
        inner = repr(secret)[1:-1]
        forms.update({secret, quote(secret, safe=""), quote_plus(secret), inner, repr(secret)})
    for form in sorted(forms, key=len, reverse=True):
        text = text.replace(form, REDACTED)
    return text


# -- errors of the driver ----------------------------------------------------------------


def _is_db_error(error: BaseException) -> bool:
    return hasattr(error, "pgcode") or type(error).__module__.split(".")[0] == "psycopg2"


def _sql_error(error: BaseException, timeout: int) -> tuple[str, str]:
    """``(message for the model, short category for the log)`` of an error raised while running the SQL."""
    pgcode = getattr(error, "pgcode", None)
    if pgcode == "57014":
        return f"la query ha superato il timeout di {timeout} s (db.timeout_seconds)", "timeout"
    if pgcode == "25006":
        return "il database è in sola lettura per questa chiamata: scrittura non ammessa", "sola lettura"
    diag = getattr(error, "diag", None)
    message = getattr(diag, "message_primary", None) or (str(error).strip().splitlines() or [""])[0]
    prefix = f"errore SQL ({pgcode})" if pgcode else "errore SQL"
    return f"{prefix}: {message}"[:MAX_ERROR], f"sql {pgcode or type(error).__name__}"


def _psycopg2_connect(**params: Any) -> Any:
    """Import the driver at the first call, so ``tools/list`` works even without it (DB-05)."""
    try:
        import psycopg2
    except ImportError:
        raise rpc.ToolError("psycopg2 non è disponibile nell'ambiente del plugin") from None
    return psycopg2.connect(**params)


# -- service -----------------------------------------------------------------------------


class Service:
    """State of the server: the home, the environment, the logger and the way to connect."""

    def __init__(
        self,
        home: Path,
        *,
        environ: Mapping[str, str] | None = None,
        cwd: str | os.PathLike[str] | None = None,
        log: Callable[[str, str], None] | None = None,
        connect: Callable[..., Any] | None = None,
    ) -> None:
        self.home = Path(home)
        self.environ = os.environ if environ is None else environ
        self._cwd = cwd
        self.log = log or (lambda level, message: None)
        self._connect = connect or _psycopg2_connect

    # -- shared steps ------------------------------------------------------------------

    def _resolve(self, explicit: Any) -> tuple[str, dict[str, Any]]:
        if explicit is not None and not isinstance(explicit, str):
            raise rpc.ToolError("project deve essere una stringa (lo slug del progetto)")
        try:
            projects = registry.load(self.home)
            slug = project_mod.resolve(projects, explicit, self.environ, self._cwd or os.getcwd())
        except (registry.RegistryError, project_mod.ProjectError) as e:
            raise rpc.ToolError(str(e)) from None
        return slug, projects[slug]

    @staticmethod
    def _settings(slug: str, entry: Mapping[str, Any]) -> dict[str, Any]:
        """The ``db.*`` settings of the project, from the registry only (BUG-36)."""
        flat = flatten(entry)
        values: dict[str, Any] = {}
        for key, spec in PROJECT_SCHEMA.items():
            if not key.startswith("db.") or spec.secret:
                continue
            value = flat.get(key, spec.default_value())
            broken = check_value(spec, value)
            if broken:
                raise rpc.ToolError(f"{key} del progetto {slug}: {broken}")
            values[key[3:]] = value
        if not values["enabled"]:
            raise rpc.ToolError(f"il DB del progetto {slug} non è abilitato (db.enabled)")
        for field in ("host", "port", "database", "user"):
            if values[field] in ("", None):
                raise rpc.ToolError(f"manca db.{field} per il progetto {slug}")
        return values

    def _password(self, slug: str) -> str:
        key = f"db.{slug}.password"
        try:
            password = secrets_mod.resolve_for_runtime(self.home, key)
        except secrets_mod.SecretError as e:
            raise rpc.ToolError(str(e)) from None
        if not password:
            raise rpc.ToolError(
                f"password del DB non impostata: configurala dalla dashboard o con {env_name(key)}"
            )
        return password

    # -- tool --------------------------------------------------------------------------

    def query(self, arguments: dict) -> dict:
        started = time.perf_counter()
        sql = check_statement(arguments.get("sql"))
        requested = arguments.get("limit")
        if requested is not None and (isinstance(requested, bool) or not isinstance(requested, int) or requested < 1):
            raise rpc.ToolError(f"limit deve essere un intero maggiore di 0 (ricevuto {requested!r})")

        slug, entry = self._resolve(arguments.get("project"))
        settings = self._settings(slug, entry)
        password = self._password(slug)
        limit = settings["row_limit"] if requested is None else min(requested, settings["row_limit"])
        try:
            columns, rows, truncated = self._run(slug, settings, password, sql, limit)
        except rpc.ToolError as e:
            raise rpc.ToolError(redact(str(e), [password])) from None
        except Exception as e:  # the log gets the class only: a message may hold the password or the SQL
            self.log("ERROR", f"db_query project={slug}: eccezione {type(e).__name__}")
            raise rpc.ToolError(rpc.GENERIC_ERROR) from None
        elapsed = int((time.perf_counter() - started) * 1000)
        self.log("INFO", f"db_query project={slug} righe={len(rows)} ms={elapsed}")
        return {
            "project": slug,
            "columns": columns,
            "rows": [[json_safe(v) for v in row] for row in rows],
            "row_count": len(rows),
            "truncated": truncated,
            "limit": limit,
        }

    def _run(
        self, slug: str, settings: Mapping[str, Any], password: str, sql: str, limit: int
    ) -> tuple[list[str], list[Any], bool]:
        params = {
            "host": settings["host"],
            "port": settings["port"],
            "dbname": settings["database"],
            "user": settings["user"],
            "password": password,
            "sslmode": settings["sslmode"],
            "connect_timeout": CONNECT_TIMEOUT,
            "application_name": APPLICATION_NAME,
        }
        try:
            connection = self._connect(**params)
        except rpc.ToolError:
            raise
        except Exception as e:  # never the message of the driver: it can echo the connection data
            self.log("ERROR", f"db_query project={slug}: connessione non riuscita ({type(e).__name__})")
            raise rpc.ToolError(
                f"connessione non riuscita: {type(e).__name__} "
                f"(host {settings['host']}:{settings['port']}, database {settings['database']}, "
                f"utente {settings['user']})"
            ) from None
        timeout = settings["timeout_seconds"]
        try:
            connection.set_session(readonly=True)
            cursor = connection.cursor()
            cursor.execute(f"SET LOCAL statement_timeout = {int(timeout) * 1000}")
            cursor.execute(wrap(sql, limit))
            fetched = list(cursor.fetchmany(limit + 1))
            columns = [description[0] for description in (cursor.description or [])]
        except Exception as e:
            if not _is_db_error(e):
                raise
            message, category = _sql_error(e, timeout)
            self.log("ERROR", f"db_query project={slug}: {category}")
            raise rpc.ToolError(message) from None
        finally:
            try:
                connection.close()
            except Exception:
                pass
        return columns, fetched[:limit], len(fetched) > limit


def build_server(
    home: Path,
    *,
    environ: Mapping[str, str] | None = None,
    cwd: str | os.PathLike[str] | None = None,
    log: Callable[[str, str], None] | None = None,
    connect: Callable[..., Any] | None = None,
) -> rpc.Server:
    """The ``db`` server. ``environ``, ``cwd`` and ``connect`` are parameters for the tests."""
    service = Service(home, environ=environ, cwd=cwd, log=log, connect=connect)
    tool = rpc.Tool(
        "db_query",
        "Esegue una query SQL di sola lettura (una sola SELECT, WITH o VALUES) sul database PostgreSQL "
        "del progetto. Le righe sono limitate.",
        QUERY_SCHEMA,
        service.query,
    )
    return rpc.Server(SERVER_NAME, rpc.plugin_version(), [tool], log=service.log)


def main(argv: list[str] | None = None) -> int:
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        print(f"{rpc.PREFIX} {e}", file=sys.stderr, flush=True)
        return 2
    log = rpc.make_logger(home_mod.paths(home).logs, LOG_NAME)
    return rpc.serve_stdio(build_server(home, log=log))


if __name__ == "__main__":
    sys.exit(main())
