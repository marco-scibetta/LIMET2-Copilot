"""Read-only diagnosis of the LIMET2-Copilot environment (CL-04; RF-37, UC-14).

Nothing here installs, starts, stops or writes anything. Every check has its own timeout and
its own exception guard: one that fails or hangs is reported and the others still run (CL-04.6).
Exit code 1 only when at least one check is ``error`` (CL-04.7). Messages never carry a secret.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlparse

from limet2 import config_schema, home as home_mod

OK, WARN, ERROR, INFO = "ok", "warn", "error", "info"
STATUSES = (OK, WARN, ERROR, INFO)

# Mirrors of the values fixed in setup.py and pyproject.toml; a unit test keeps them aligned.
UV_MIN = (0, 9)
OLLAMA_MIN = (0, 11, 10)
GRAPHIFY_VERSION = "0.9.32"
PLUGIN_NAME = "limet2-copilot"
FOREIGN_QDRANT_PORT = 6333
GENERIC_VARIABLES = ("QDRANT_URL", "OLLAMA_URL", "EMBEDDING_MODEL", "PROJECT")
PROBE_QUERY = "LIMET2 doctor probe"

TIMEOUT_FAST = 8.0
TIMEOUT_SLOW = 30.0
TIMEOUT_SEARCH = 60.0


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    status: str
    cause: str
    remedy: str = ""
    command: str = ""


# --- injectable edges ---------------------------------------------------------------------


def _run(argv: Sequence[str], timeout: float) -> tuple[int, str]:
    """Run a command without a shell. Returns (code, output); 127 not found, 124 timeout."""
    exe = shutil.which(argv[0])
    if exe is None:
        return 127, f"command not found: {argv[0]}"
    try:
        done = subprocess.run(
            [exe, *argv[1:]],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except OSError as e:
        return 127, f"{type(e).__name__}: {e}"
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def _http(method: str, url: str, body: bytes | None, timeout: float) -> tuple[int, bytes] | None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(1_000_000)
    except urllib.error.HTTPError as e:
        return e.code, e.read(65536)
    except (OSError, ValueError, http.client.HTTPException):
        return None


def _tcp_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.0):
            return True
    except OSError:
        return False


@dataclass
class Context:
    home: Path
    plugin_dir: Path
    cwd: Path
    environ: Mapping[str, str]
    project: str | None = None
    run: Callable[[Sequence[str], float], tuple[int, str]] = _run
    http: Callable[[str, str, bytes | None, float], tuple[int, bytes] | None] = _http
    which: Callable[[str], str | None] = shutil.which
    tcp_open: Callable[[int], bool] = _tcp_open
    connect: Callable[..., Any] | None = None
    make_embedder: Callable[[Any], Any] | None = None
    make_client: Callable[[str], Any] | None = None

    @property
    def paths(self) -> home_mod.HomePaths:
        return home_mod.paths(self.home)


# --- small helpers ------------------------------------------------------------------------


def _version(text: str, parts: int) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)\.(\d+)" + (r"\.(\d+)" if parts == 3 else ""), text)
    return tuple(int(g) for g in m.groups()) if m else None


def _dotted(version: tuple[int, ...]) -> str:
    return ".".join(map(str, version))


def venv_python(paths: home_mod.HomePaths) -> Path:
    return paths.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def venv_graphify_mcp(paths: home_mod.HomePaths) -> Path:
    return paths.venv / ("Scripts/graphify-mcp.exe" if os.name == "nt" else "bin/graphify-mcp")


def setup_command(ctx: Context, *flags: str) -> str:
    script = ctx.plugin_dir / "scripts" / "setup.py"
    base = f'uv run --no-project --no-config --managed-python --python 3.12 "{script}"'
    return " ".join([base, *flags])


def _setting(config: Mapping[str, Any] | None, key: str) -> Any:
    if config is not None and key in config:
        return config[key]
    return config_schema.SCHEMA[key].default_value()


def _load_config(ctx: Context) -> Any:
    """The effective configuration, or None if it cannot be read (the ``config`` check says why)."""
    try:
        from limet2 import config

        return config.load(ctx.home).values
    except Exception:
        return None


def _ollama_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.hostname == "localhost":
        port = f":{parsed.port}" if parsed.port else ""
        parsed = parsed._replace(netloc=f"127.0.0.1{port}")
    return parsed.geturl().rstrip("/")


def _json(body: bytes) -> dict | None:
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


# --- checks -------------------------------------------------------------------------------


def check_uv(ctx: Context) -> Check:
    code, out = ctx.run(["uv", "--version"], TIMEOUT_FAST)
    if code != 0:
        return Check("uv", "uv", ERROR, "uv not found in PATH", "install uv: https://docs.astral.sh/uv/")
    found = _version(out, 2)
    if found is None or found < UV_MIN:
        return Check(
            "uv", "uv", ERROR, f"uv >= {_dotted(UV_MIN)} required (found: {out.strip() or 'unknown'})",
            "update uv", "uv self update",
        )  # fmt: skip
    return Check("uv", "uv", OK, out.strip())


def check_data_dir(ctx: Context) -> Check:
    if not ctx.home.is_dir():
        return Check(
            "data-dir", "Data folder", ERROR, f"{ctx.home} does not exist",
            "run the setup", setup_command(ctx),
        )  # fmt: skip
    if not os.access(ctx.home, os.W_OK):
        return Check("data-dir", "Data folder", ERROR, f"{ctx.home} is not writable", "fix the folder permissions")
    return Check("data-dir", "Data folder", OK, os.fspath(ctx.home))


def check_venv(ctx: Context) -> Check:
    paths = ctx.paths
    python = venv_python(paths)
    if not python.is_file():
        return Check(
            "venv", "Python environment", ERROR, f"no Python environment at {paths.venv}",
            "run the setup", setup_command(ctx),
        )  # fmt: skip
    try:
        marker = json.loads(paths.venv_marker.read_text(encoding="utf-8"))
        lock = hashlib.sha256((ctx.plugin_dir / "uv.lock").read_bytes()).hexdigest()
    except (OSError, ValueError):
        return Check(
            "venv", "Python environment", WARN, "environment marker or uv.lock not readable",
            "repair the environment", setup_command(ctx, "--repair"),
        )  # fmt: skip
    if not isinstance(marker, dict) or marker.get("uv_lock_sha256") != lock:
        return Check(
            "venv", "Python environment", WARN, "the environment does not match uv.lock",
            "update the environment", setup_command(ctx),
        )  # fmt: skip
    return Check("venv", "Python environment", OK, f"aligned with uv.lock (Python {marker.get('python', '?')})")


def check_config(ctx: Context) -> Check:
    try:
        from limet2 import config

        config.load(ctx.home)
    except Exception as e:
        return Check("config", "Configuration", ERROR, str(e) or type(e).__name__, "fix config.yaml or the LIMET2_* variable named above")
    return Check("config", "Configuration", OK, "valid")


def check_qdrant(ctx: Context, config: Mapping[str, Any] | None) -> Check:
    from limet2 import qdrant_ctl

    url = str(_setting(config, "infra.qdrant.url"))
    managed = bool(_setting(config, "infra.qdrant.managed"))
    st = qdrant_ctl.status(ctx.paths.qdrant, url, managed)
    if st.state == qdrant_ctl.ATTIVO:
        if st.ready:
            return Check("qdrant", "Qdrant", OK, f"running, /readyz answers ({st.version or 'version unknown'})")
        return Check("qdrant", "Qdrant", ERROR, "the process runs but /readyz does not answer", "wait a few seconds and run doctor again; if it persists, check the Qdrant log in the data folder")
    if st.state == qdrant_ctl.ESTRANEO:
        return Check("qdrant", "Qdrant", ERROR, st.detail, "free the port or change infra.qdrant.port in config.yaml")
    if not managed:
        return Check("qdrant", "Qdrant", ERROR, f"external Qdrant not reachable at {url}", "start it or fix infra.qdrant.url in config.yaml")
    return Check(
        "qdrant", "Qdrant", WARN, "not running",
        "it starts by itself with the next Copilot session or CEREBRO call",
    )  # fmt: skip


def check_ollama(ctx: Context, config: Mapping[str, Any] | None) -> Check:
    from limet2 import embed

    url = _ollama_url(str(_setting(config, "infra.ollama.url")))
    model = str(_setting(config, "infra.ollama.model"))
    dim = int(_setting(config, "infra.ollama.dim"))
    answer = ctx.http("GET", f"{url}/api/version", None, 5.0)
    if answer is None or answer[0] != 200:
        return Check(
            "ollama", "Ollama", ERROR, f"Ollama does not answer at {url}",
            "start the Ollama application or run `ollama serve`, or fix infra.ollama.url in config.yaml",
            "ollama serve",
        )  # fmt: skip
    data = _json(answer[1]) or {}
    text = str(data.get("version", ""))
    found = _version(text, 3)
    if found is None or found < OLLAMA_MIN:
        return Check(
            "ollama", "Ollama", ERROR, f"Ollama >= {_dotted(OLLAMA_MIN)} required (found: {text or 'unknown'})",
            "update Ollama from https://ollama.com/download",
        )  # fmt: skip
    tags = ctx.http("GET", f"{url}/api/tags", None, 5.0)
    listed = (_json(tags[1]) or {}).get("models") if tags and tags[0] == 200 else None
    names = {
        embed.base_name(str(m.get("name") or m.get("model") or ""))
        for m in (listed or [])
        if isinstance(m, dict)
    }
    if embed.base_name(model) not in names:
        return Check(
            "ollama", "Ollama", ERROR, f"model {model} is not installed",
            "run the setup: it downloads the model", setup_command(ctx),
        )  # fmt: skip
    body = json.dumps({"model": model, "input": "probe"}).encode("utf-8")
    probe = ctx.http("POST", f"{url}/api/embed", body, 25.0)
    result = _json(probe[1]) if probe and probe[0] == 200 else None
    vectors = (result or {}).get("embeddings")
    if not (isinstance(vectors, list) and vectors and isinstance(vectors[0], list)):
        return Check("ollama", "Ollama", ERROR, f"test embedding with {model} failed", "check that the model is an embedding model, or change infra.ollama.model")
    if len(vectors[0]) != dim:
        return Check(
            "ollama", "Ollama", ERROR, f"{model} returns {len(vectors[0])} dimensions, infra.ollama.dim is {dim}",
            f"set infra.ollama.dim to {len(vectors[0])} (a changed model needs a re-index with --force)",
        )  # fmt: skip
    return Check("ollama", "Ollama", OK, f"Ollama {text}, model {model}, {dim} dimensions")


def check_graphify(ctx: Context) -> Check:
    paths = ctx.paths
    python = venv_python(paths)
    if not python.is_file():
        return Check("graphify", "Graphify", INFO, "not checked: the Python environment is missing")
    code, out = ctx.run(
        [str(python), "-c", "import importlib.metadata as m; print(m.version('graphifyy'))"], TIMEOUT_FAST * 2
    )
    found = out.strip() if code == 0 else ""
    if found != GRAPHIFY_VERSION:
        return Check(
            "graphify", "Graphify", ERROR, f"graphifyy {GRAPHIFY_VERSION} required (found: {found or 'missing'})",
            "repair the environment", setup_command(ctx, "--repair"),
        )  # fmt: skip
    if not venv_graphify_mcp(paths).is_file():
        return Check(
            "graphify", "Graphify", ERROR, "graphify-mcp is missing from the environment",
            "repair the environment", setup_command(ctx, "--repair"),
        )  # fmt: skip
    return Check("graphify", "Graphify", OK, f"graphifyy {found}")


def check_plugin(ctx: Context) -> Check:
    code, out = ctx.run(["copilot", "plugin", "list"], TIMEOUT_SLOW)
    if code == 127:
        return Check("plugin", "Plugin", WARN, "GitHub Copilot CLI (`copilot`) not found in PATH", "install it, or run doctor from a shell where it is available")
    if code != 0:
        return Check("plugin", "Plugin", WARN, "`copilot plugin list` failed", "run it by hand to see the error")
    lines = [line for line in out.splitlines() if PLUGIN_NAME in line]
    if not lines:
        return Check(
            "plugin", "Plugin", WARN, f"{PLUGIN_NAME} is not in the installed plugins",
            "install it from the marketplace",
            "copilot plugin install limet2-copilot@limet2-marketplace",
        )  # fmt: skip
    if any("[disabled]" in line for line in lines):
        return Check("plugin", "Plugin", WARN, f"{PLUGIN_NAME} is installed but disabled", "enable it", f"copilot plugin enable {PLUGIN_NAME}")
    return Check("plugin", "Plugin", OK, lines[0].strip(" •\t"))


def _project_entry(ctx: Context) -> tuple[str | None, dict | None, Check | None]:
    """(slug, registry entry, problem). No project selected is not a problem: the dependent checks say so."""
    from limet2 import registry
    from limet2.mcp import project as project_mod

    try:
        projects = registry.load(ctx.home)
    except registry.RegistryError as e:
        return None, None, Check("project", "Project", ERROR, str(e), "fix projects.json")
    try:
        slug = project_mod.resolve(projects, ctx.project, ctx.environ, ctx.cwd)
    except project_mod.ProjectError as e:
        if ctx.project:
            return None, None, Check("project", "Project", ERROR, str(e), "pass the slug of a registered project")
        return None, None, Check("project", "Project", INFO, f"no project selected: {e}")
    return slug, projects[slug], Check("project", "Project", INFO, f"project {slug}")


def check_db(ctx: Context, slug: str, entry: Mapping[str, Any]) -> Check:
    from limet2.mcp import db as db_mod
    from limet2.mcp import rpc

    service = db_mod.Service(ctx.home, environ=ctx.environ, cwd=ctx.cwd)
    try:
        settings = service._settings(slug, entry)
    except rpc.ToolError as e:
        if "non è abilitato" in str(e):
            return Check("db", "Database", INFO, f"the database of {slug} is not enabled (db.enabled)")
        return Check("db", "Database", ERROR, str(e), f"fix the db.* settings of {slug}")
    try:
        password = service._password(slug)
    except rpc.ToolError as e:
        return Check("db", "Database", ERROR, str(e), "set the password from the dashboard or with the LIMET2_* variable")
    where = f"{settings['host']}:{settings['port']}, database {settings['database']}, user {settings['user']}"
    connect = ctx.connect or db_mod._psycopg2_connect
    try:
        connection = connect(
            host=settings["host"], port=settings["port"], dbname=settings["database"], user=settings["user"],
            password=password, sslmode=settings["sslmode"], connect_timeout=5, application_name="limet2-doctor",
        )  # fmt: skip
    except Exception as e:  # the driver message can echo the connection data
        return Check("db", "Database", ERROR, f"connection failed ({type(e).__name__}) to {where}", "check that the server is up and the credentials are right")
    try:
        connection.set_session(readonly=True)
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
    except Exception as e:
        return Check("db", "Database", ERROR, f"test query failed ({type(e).__name__}) on {where}", "check the user's permissions")
    finally:
        try:
            connection.close()
        except Exception:
            pass
    return Check("db", "Database", OK, f"read-only connection works ({where})")


def check_vcs(ctx: Context, slug: str, entry: Mapping[str, Any], backend_factory: Callable[[Any], Any] | None = None) -> Check | None:
    """Silent and offline unless the project turned VCS on; then one read-only call to the remote."""
    vcs = entry.get("vcs")
    enabled = vcs.get("enabled") if isinstance(vcs, dict) else entry.get("vcs.enabled")
    if enabled is not True:
        return None
    from limet2.vcs import ops
    from limet2.vcs import settings as vcs_settings

    title = "Remote repository"
    try:
        s = vcs_settings.from_entry(ctx.home, slug, entry)
        info = ops.test_connection(s, (backend_factory or ops._backend)(s))
    except vcs_settings.VcsError as e:
        return Check("vcs", title, ERROR, e.errore + (f" ({e.causa})" if e.causa else ""), e.rimedio)
    if s.can_write and not info["can_push"]:
        return Check("vcs", title, WARN, f"connected to {info['repo']}, but the token cannot push",
                     "use a token with write access, or set vcs.mode to read")
    return Check("vcs", title, OK, f"connected to {info['repo']} as {info['user']} (mode {s.mode})")

def check_search(ctx: Context, config: Mapping[str, Any] | None, slug: str) -> Check:
    from limet2 import embed, qdrant

    url = str(_setting(config, "infra.qdrant.url"))
    index = f"run `scripts/cerebro.py ingest {slug}`"
    try:
        with qdrant.contact_guard(ctx.home, config or {}):
            client = ctx.make_client(url) if ctx.make_client else qdrant.Client(url, retries=1, backoff=(), read_timeout=15.0)
            collection = qdrant.collection_name(slug)
            if not client.collection_exists(collection):
                return Check("search", "CEREBRO search", WARN, f"project {slug} has no index yet", f"index it: {index}")
            if client.count(collection) == 0:
                return Check("search", "CEREBRO search", WARN, f"the index of {slug} is empty", f"index it: {index}")
            embedder = (
                ctx.make_embedder(config)
                if ctx.make_embedder
                else embed.Embedder.from_config(config or {}, retries=1, backoff=(), timeout=40.0, log=lambda message: None)
            )
            vector = embedder.embed_texts([PROBE_QUERY], "query")[0]
            hits = client.search(collection, vector, 1)
    except (qdrant.QdrantError, embed.EmbedError) as e:
        return Check("search", "CEREBRO search", ERROR, f"control query failed: {e}", "check Qdrant and Ollama above")
    if not hits:
        return Check("search", "CEREBRO search", WARN, "the control query returned nothing", f"re-index: {index}")
    payload = hits[0].get("payload") or {}
    return Check(
        "search", "CEREBRO search", OK,
        f"first result: {payload.get('source', '?')} (score {float(hits[0].get('score') or 0.0):.3f})",
    )  # fmt: skip


def check_instructions(root: Path | None, slug: str) -> Check:
    """The rules R1…R9 reach the agent only through the instruction block (CL-09.2)."""
    from limet2 import instructions

    if root is None:
        return Check("instructions", "Agent instructions", INFO, f"project {slug} has no root folder")
    expected = instructions.render_block(slug)
    stale: list[str] = []
    for target, relative in instructions.TARGETS.items():
        try:
            text = (root / relative).read_bytes().decode("utf-8").replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError):
            continue
        begin, finish = text.find(instructions.START), text.find(instructions.END)
        if begin < 0 or finish < begin:
            continue
        if text[begin : finish + len(instructions.END)] == expected:
            return Check("instructions", "Agent instructions", OK, f"block up to date in {relative.as_posix()}")
        stale.append(relative.as_posix())
    command = f"run `limet.py instructions --project {slug} --target copilot` (or `--target agents`)"
    if stale:
        return Check("instructions", "Agent instructions", WARN, f"the block in {stale[0]} is out of date", command)
    return Check(
        "instructions", "Agent instructions", WARN,
        "no instruction block: the always-on rules do not reach the agent", command,
    )  # fmt: skip


def _read_text(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _read_object(path: Path) -> dict:
    text = _read_text(path)
    if text is None:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


# The only place that names the other product (exception E-01): Copilot also reads its project files.
PREVIOUS_SETTINGS = (Path(".claude") / "settings.json", Path(".claude") / "settings.local.json")
PREVIOUS_PLUGIN = "limet@limet-marketplace"
PREVIOUS_BLOCK = "<!-- LIMET:START -->"
PREVIOUS_RULES = Path(".claude") / "rules"
PREVIOUS_INSTRUCTIONS = "CLAUDE.md"
OWN_MCP_SERVERS = ("cerebro", "db", "graphify")


def check_coexistence(root: Path | None) -> Check | None:
    """Warns when LIMET2 (previous version) is also active in the project; reads files, changes nothing (RF-29)."""
    if root is None:
        return None
    signals: list[str] = []
    for relative in PREVIOUS_SETTINGS:
        enabled = _read_object(root / relative).get("enabledPlugins")
        if isinstance(enabled, dict) and enabled.get(PREVIOUS_PLUGIN) is True:
            signals.append(f"{PREVIOUS_PLUGIN} is enabled in {relative.as_posix()}")
    mcp = _read_object(root / ".mcp.json")
    servers = mcp.get("mcpServers", mcp.get("servers"))
    clashing = [name for name in OWN_MCP_SERVERS if isinstance(servers, dict) and name in servers]
    if clashing:
        signals.append(f".mcp.json defines MCP servers with the plugin's names ({', '.join(clashing)})")
    candidates = [root / PREVIOUS_INSTRUCTIONS]
    try:
        candidates += sorted((root / PREVIOUS_RULES).rglob("*.md"))
    except OSError:
        pass
    for path in candidates:
        text = _read_text(path)
        if text is not None and PREVIOUS_BLOCK in text:
            signals.append(f"{path.relative_to(root).as_posix()} carries the instruction block of LIMET2 (previous version)")
    if not signals:
        return Check("coexistence", "Coexistence", OK, "no sign of LIMET2 (previous version) in this project")
    return Check(
        "coexistence", "Coexistence", WARN, "; ".join(signals),
        "if you work with Copilot here, disable LIMET2 (previous version) in this project: "
        "its hooks and instructions are read by Copilot too and may duplicate or contradict this plugin's",
    )  # fmt: skip


def foreign_checks(ctx: Context, config: Mapping[str, Any] | None, root: Path | None) -> list[Check]:
    """Things that exist outside the plugin: reported, never used (CL-04.4, RF-47)."""
    found: list[Check] = []
    path = ctx.which("graphify")
    if path:
        found.append(Check("foreign-graphify", "Foreign Graphify", INFO, f"a graphify in PATH ({path}) is ignored: the plugin uses its own"))
    own_port = urlparse(str(_setting(config, "infra.qdrant.url"))).port
    if own_port != FOREIGN_QDRANT_PORT and ctx.tcp_open(FOREIGN_QDRANT_PORT):
        found.append(Check("foreign-qdrant", "Foreign Qdrant", INFO, f"something listens on port {FOREIGN_QDRANT_PORT} (default Qdrant port): it is ignored"))
    for name in GENERIC_VARIABLES:
        if ctx.environ.get(name, "").strip():
            found.append(Check(f"foreign-env-{name.lower()}", f"Variable {name}", INFO, f"{name} is set but ignored: use config.yaml or LIMET2_* variables"))
    for folder in dict.fromkeys(p for p in (ctx.cwd, root) if p):
        if (Path(folder) / ".env").is_file():
            found.append(Check("foreign-dotenv", "File .env", INFO, f"{Path(folder) / '.env'} is ignored: the plugin never reads .env files"))
    return found


# --- running ------------------------------------------------------------------------------


def _guard(check_id: str, title: str, func: Callable[[], Any], timeout: float) -> Any:
    """Run ``func`` with a timeout; an exception or a hang becomes an ``error`` check (CL-04.6)."""
    box: dict[str, Any] = {}

    def target() -> None:
        try:
            box["value"] = func()
        except ImportError as e:
            box["value"] = Check(check_id, title, ERROR, f"module not available ({e.name or e}): run doctor from the plugin environment")
        except Exception as e:  # a message may hold data we must not show: class only
            box["value"] = Check(check_id, title, ERROR, f"the check failed ({type(e).__name__})")

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return Check(check_id, title, ERROR, f"the check timed out after {timeout:g} s")
    return box["value"]


def run_checks(ctx: Context) -> list[Check]:
    config = _load_config(ctx)
    checks: list[Check] = []

    def add(value: Any) -> None:
        if isinstance(value, Check):
            checks.append(value)
        elif value:
            checks.extend(value)

    add(_guard("uv", "uv", lambda: check_uv(ctx), TIMEOUT_FAST))
    add(_guard("data-dir", "Data folder", lambda: check_data_dir(ctx), TIMEOUT_FAST))
    add(_guard("venv", "Python environment", lambda: check_venv(ctx), TIMEOUT_FAST))
    add(_guard("config", "Configuration", lambda: check_config(ctx), TIMEOUT_FAST))
    qdrant_check = _guard("qdrant", "Qdrant", lambda: check_qdrant(ctx, config), TIMEOUT_FAST)
    ollama_check = _guard("ollama", "Ollama", lambda: check_ollama(ctx, config), TIMEOUT_SLOW)
    add(qdrant_check)
    add(ollama_check)
    add(_guard("graphify", "Graphify", lambda: check_graphify(ctx), TIMEOUT_SLOW))
    add(_guard("plugin", "Plugin", lambda: check_plugin(ctx), TIMEOUT_SLOW + 5))

    selected = _guard("project", "Project", lambda: _project_entry(ctx), TIMEOUT_FAST)
    slug = entry = None
    if isinstance(selected, Check):
        add(selected)
    else:
        slug, entry, note = selected
        add(note)
    if slug and entry is not None:
        add(_guard("db", "Database", lambda: check_db(ctx, slug, entry), TIMEOUT_FAST * 2))
        add(_guard("vcs", "Remote repository", lambda: check_vcs(ctx, slug, entry), TIMEOUT_SLOW))
        project_root = Path(entry["root"]) if isinstance(entry.get("root"), str) and entry["root"] else None
        add(_guard("instructions", "Agent instructions", lambda: check_instructions(project_root, slug), TIMEOUT_FAST))
        if qdrant_check.status == OK and ollama_check.status == OK:
            add(_guard("search", "CEREBRO search", lambda: check_search(ctx, config, slug), TIMEOUT_SEARCH))
        else:
            add(Check("search", "CEREBRO search", INFO, "not run: Qdrant or Ollama is not healthy"))
    root = Path(entry["root"]) if entry and isinstance(entry.get("root"), str) else None
    add(_guard("coexistence", "Coexistence", lambda: check_coexistence(root), TIMEOUT_FAST))
    add(_guard("foreign", "Foreign installations", lambda: foreign_checks(ctx, config, root), TIMEOUT_FAST))
    return checks


def collect(ctx: Context) -> dict:
    checks = run_checks(ctx)
    counts = {s: sum(1 for c in checks if c.status == s) for s in STATUSES}
    return {
        "home": os.fspath(ctx.home),
        "project": ctx.project,
        "checks": [asdict(c) for c in checks],
        "summary": counts,
        "exit_code": 1 if counts[ERROR] else 0,
    }


def render(report: dict) -> str:
    """Plain-text report of ``collect``."""
    tags = {OK: " OK ", WARN: "WARN", ERROR: "FAIL", INFO: "INFO"}
    lines = [f"LIMET2 doctor - data folder {report['home']}"]
    for c in report["checks"]:
        lines.append(f"[{tags[c['status']]}] {c['title']}: {c['cause']}")
        if c["remedy"]:
            lines.append(f"       Remedy: {c['remedy']}")
        if c["command"]:
            lines.append(f"       Run: {c['command']}")
    s = report["summary"]
    lines.append(f"Summary: {s[OK]} ok, {s[WARN]} warn, {s[ERROR]} error, {s[INFO]} info")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None, cwd: str | os.PathLike[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="doctor", description="Read-only check of the LIMET2-Copilot environment.")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--project", help="slug of the project to check (default: the one of the current folder)")
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        report = {
            "home": None, "project": args.project, "summary": {OK: 0, WARN: 0, ERROR: 1, INFO: 0}, "exit_code": 1,
            "checks": [asdict(Check("home", "Data folder", ERROR, str(e), "set LIMET2_HOME to an absolute path outside the plugin"))],
        }  # fmt: skip
    else:
        ctx = Context(home, home_mod.PLUGIN_DIR, Path(cwd or os.getcwd()), os.environ, args.project)
        report = collect(ctx)
    print(json.dumps(report, indent=2) if args.json else render(report))
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
