"""Guardrail: decides whether a shell command may run (HK-02, HK-03, DH-01, DH-06).

Standard library only: it runs inside the hook trampoline, without the venv.
It never allows explicitly and never raises: any internal error means "no opinion".
The comparison is on executable and sub-command, not on the text of arguments, so
``echo "git push"`` is fine. Tokenizing is deliberately simple (quotes and
whitespace, no backslash escapes) because Windows paths use backslashes.
"""

from __future__ import annotations

import json
import re

MAX_DEPTH = 3
SHELL_TOOLS = ("bash", "powershell")

RULE_BUILD = "build/test"
RULE_PERSIST = "effetti persistenti"
RULE_DESTRUCTIVE = "comando distruttivo"
RULE_VCS_APPLY = "scrittura sul repository remoto"

ADVICE = {
    RULE_BUILD: "non eseguire build o test: dai all'utente il comando da lanciare con `!` e attendi l'esito (vedi limet-test)",
    RULE_PERSIST: "non eseguire comandi con effetti persistenti: mostra il comando all'utente, che lo lancia con `!`",
    RULE_DESTRUCTIVE: "non eseguire comandi distruttivi: chiedi all'utente di eseguirlo con `!` se è davvero voluto",
    RULE_VCS_APPLY: "scrive sul repository remoto: mostra l'anteprima all'utente e applicala solo dopo il suo OK esplicito",
}

# --- rule data (DH-06) ---------------------------------------------------------

ALWAYS_BUILD = {"mvn", "mvnw", "gradle", "gradlew", "pytest", "py.test"}
SUBCOMMAND_BUILD = {
    "npm": {"test", "build", "t", "tst"},
    "yarn": {"test", "build"},
    "pnpm": {"test", "build"},
    "cargo": {"test", "build"},
    "go": {"test", "build"},
    "make": {"test", "build"},
    "dotnet": {"test", "build"},
}
RUN_RUNNERS = {"npm", "yarn", "pnpm"}
NPX_BUILD = {"jest", "vitest"}
PYTHON_MODULES = {"pytest", "unittest"}
RUN_TESTS_SCRIPT = "run-tests"

GIT_PERSISTENT = {"commit", "push", "rebase", "merge"}
PAIR_PERSISTENT = {
    ("gh", "pr", "merge"), ("glab", "mr", "merge"),
    ("gh", "pr", "close"), ("gh", "issue", "close"), ("glab", "mr", "close"), ("glab", "issue", "close"),
}
SUB_PERSISTENT = {("kubectl", "apply"), ("terraform", "apply")}
DEPLOY_WORDS = {"migrate", "deploy"}
DEPLOY_TOOLS = {
    "flyway", "liquibase", "prisma", "rails", "rake", "manage.py", "django-admin", "cdk", "sam",
    "serverless", "sls", "firebase", "vercel", "netlify", "fly", "flyctl", "heroku",
}

GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
GIT_STASH_DESTRUCTIVE = {"drop", "clear"}

TRANSPARENT_PREFIXES = {"sudo", "env", "command", "time", "nohup", "exec"}
POSIX_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
POWERSHELLS = {"powershell", "pwsh"}
EXECUTABLE_SUFFIXES = (".exe", ".cmd", ".bat", ".ps1", ".sh")

_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_RM_FLAGS = re.compile(r"^-[rRfivIdPx]*[rRf][rRfivIdPx]*$")
_PYTHON = re.compile(r"^(python[\d.]*|py)$")


# --- parsing ---------------------------------------------------------------------


def split_segments(command: str) -> list[str]:
    """Split on ``; && || | & ( ) `` and newlines, outside quotes."""
    segments: list[str] = []
    current: list[str] = []
    quote = ""
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            current.append(ch)
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
            current.append(ch)
        elif ch in ";|\n()`" or (ch == "&" and not _is_redirection(command, i)):
            segments.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    segments.append("".join(current))
    return [s for s in segments if s.strip()]


def _is_redirection(command: str, i: int) -> bool:
    before = command[i - 1] if i > 0 else ""
    after = command[i + 1] if i + 1 < len(command) else ""
    return before in "<>" or after == ">"


def tokenize(segment: str) -> list[str]:
    tokens: list[str] = []
    current: list[str] = []
    quote = ""
    started = False
    for ch in segment:
        if quote:
            if ch == quote:
                quote = ""
            else:
                current.append(ch)
        elif ch in "'\"":
            quote = ch
            started = True
        elif ch.isspace():
            if started or current:
                tokens.append("".join(current))
                current = []
                started = False
        else:
            current.append(ch)
    if started or current:
        tokens.append("".join(current))
    return tokens


def exe_name(token: str) -> str:
    name = re.split(r"[\\/]", token)[-1].lower()
    for suffix in EXECUTABLE_SUFFIXES:
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return name


def _strip_prefixes(tokens: list[str]) -> list[str]:
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if _ASSIGNMENT.match(tok):
            i += 1
        elif exe_name(tok) in TRANSPARENT_PREFIXES:
            i += 1
            while i < len(tokens) and (tokens[i].startswith("-") or _ASSIGNMENT.match(tokens[i])):
                i += 1
        else:
            break
    return tokens[i:]


def _positionals(args: list[str]) -> list[str]:
    return [a for a in args if not a.startswith("-")]


def _git_args(args: list[str]) -> list[str]:
    """Arguments of git after its global options; the first one is the sub-command."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_OPTIONS_WITH_VALUE else 1
    return args[i:]


def _wrapper_payload(exe: str, args: list[str]) -> str | None:
    """Command string carried by ``bash -c``, ``cmd /c``, ``powershell -Command`` and similar."""
    if exe in POSIX_SHELLS:
        for n, arg in enumerate(args):
            if re.fullmatch(r"-[a-z]*c[a-z]*", arg) and n + 1 < len(args):
                return args[n + 1]
        return None
    if exe == "cmd":
        for n, arg in enumerate(args):
            if arg.lower() in ("/c", "/k", "/r"):
                return " ".join(args[n + 1 :])
        return None
    if exe in POWERSHELLS:
        for n, arg in enumerate(args):
            low = arg.lower()
            if low in ("-encodedcommand", "-enc", "-e", "-ec"):
                return None
            if low in ("-command", "-c", "-com"):
                return " ".join(args[n + 1 :])
        return None
    return None


# --- rules -----------------------------------------------------------------------


def _is_build(exe: str, args: list[str]) -> bool:
    pos = _positionals(args)
    if exe in ALWAYS_BUILD:
        return True
    if exe == RUN_TESTS_SCRIPT:
        return True
    if exe in POSIX_SHELLS | POWERSHELLS and pos and exe_name(pos[0]) == RUN_TESTS_SCRIPT:
        return True
    if exe in SUBCOMMAND_BUILD and pos:
        if pos[0] in SUBCOMMAND_BUILD[exe]:
            return True
        if exe in RUN_RUNNERS and pos[0] == "run" and len(pos) > 1 and pos[1] in SUBCOMMAND_BUILD[exe]:
            return True
    if exe in ("npx", "bunx") and pos and pos[0] in NPX_BUILD:
        return True
    if _PYTHON.match(exe):
        for n, arg in enumerate(args):
            if arg == "-m" and n + 1 < len(args) and args[n + 1] in PYTHON_MODULES:
                return True
    return False


def _is_persistent(exe: str, args: list[str]) -> bool:
    pos = _positionals(args)
    if exe == "git":
        git = _git_args(args)
        return bool(git) and git[0] in GIT_PERSISTENT
    if len(pos) >= 2 and (exe, pos[0], pos[1]) in PAIR_PERSISTENT:
        return True
    if pos and (exe, pos[0]) in SUB_PERSISTENT:
        return True
    if exe in DEPLOY_WORDS:
        return True
    if exe in DEPLOY_TOOLS and pos and pos[0] in DEPLOY_WORDS:
        return True
    if _PYTHON.match(exe) and len(pos) >= 2 and exe_name(pos[0]) == "manage.py" and pos[1] in DEPLOY_WORDS:
        return True
    return False


def _is_destructive(exe: str, args: list[str]) -> bool:
    low = [a.lower() for a in args]
    if exe == "git":
        git = _git_args(args)
        if not git:
            return False
        sub, rest = git[0], git[1:]
        if sub == "reset":
            return "--hard" in rest
        if sub == "clean":
            return True
        if sub == "checkout":
            return "--" in rest or "." in rest
        if sub == "restore":
            return "." in rest
        if sub == "branch":
            return "-D" in rest
        if sub == "stash":
            return bool(rest) and rest[0] in GIT_STASH_DESTRUCTIVE
        return False
    if exe == "rm":
        return any(
            _RM_FLAGS.match(a) or a in ("--recursive", "--force") or a.lower() in ("-recurse", "-force")
            for a in args
        )
    if exe in ("remove-item", "ri"):
        return any(a.startswith(("-r", "-fo")) for a in low)
    if exe in ("rd", "rmdir", "del", "erase"):
        return "/s" in low
    return False


def _is_vcs_apply(exe: str, args: list[str]) -> bool:
    """``limet.py vcs apply``: the only command that writes to a remote repository (VCS-C1)."""
    tokens = [exe, *args]
    for n, tok in enumerate(tokens):
        if exe_name(tok) in ("limet.py", "limet"):
            pos = _positionals(tokens[n + 1 :])
            return len(pos) >= 2 and pos[0] == "vcs" and pos[1] == "apply"
    return False


def _analyze(command: str, depth: int) -> str | None:
    if depth > MAX_DEPTH:
        return None
    for segment in split_segments(command):
        tokens = _strip_prefixes(tokenize(segment))
        if not tokens:
            continue
        exe, args = exe_name(tokens[0]), tokens[1:]
        payload = _wrapper_payload(exe, args)
        if payload is not None:
            inner = _analyze(payload, depth + 1)
            if inner:
                return inner
        if _is_build(exe, args):
            return RULE_BUILD
        if _is_persistent(exe, args):
            return RULE_PERSIST
        if _is_destructive(exe, args):
            return RULE_DESTRUCTIVE
        if _is_vcs_apply(exe, args):
            return RULE_VCS_APPLY
    return None


# --- public API ------------------------------------------------------------------


def command_of(args: object) -> str | None:
    """The command string of a tool call; ``toolArgs`` may be an object or a JSON string."""
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            return None
    if isinstance(args, dict):
        command = args.get("command")
        return command if isinstance(command, str) else None
    return None


def evaluate(command: object) -> str | None:
    """Rule name that forbids ``command``, or None. Never raises."""
    if not isinstance(command, str) or not command.strip():
        return None
    try:
        return _analyze(command, 0)
    except Exception:  # noqa: BLE001 - a bug in the analysis must not block the session
        return None


def decide(tool_name: object, tool_args: object) -> dict | None:
    """The hook output for a preToolUse call: a deny object, or None to stay silent."""
    if not isinstance(tool_name, str) or tool_name.lower() not in SHELL_TOOLS:
        return None
    rule = evaluate(command_of(tool_args))
    if rule is None:
        return None
    decision = "ask" if rule == RULE_VCS_APPLY else "deny"
    return {"permissionDecision": decision, "permissionDecisionReason": f"LIMET: {rule} — {ADVICE[rule]}"}
