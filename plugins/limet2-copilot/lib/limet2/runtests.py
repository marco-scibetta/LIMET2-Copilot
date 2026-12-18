"""Compact test runner that records its outcome in the active cycle (CL-02; RF-17, Q-12).

Standard library only: it runs inside the ``limet.py`` trampoline, without the plugin venv.
The command is never passed to a shell. The exit code of the command is the exit code of
this runner (the shell version lost it).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from limet2 import cycle
from limet2.fsutil import atomic_write_text

TAIL_LINES = 60
DEFAULT_TIMEOUT = 1800.0
LOG_DIR = ("limet", ".test-logs")
EXIT_USAGE = 2
EXIT_NOT_FOUND = 127
EXIT_TIMEOUT = 124


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        try:
            os.killpg(proc.pid, 9)
        except OSError:
            proc.kill()


def _execute(command: list[str], root: Path, log: Path, timeout: float) -> tuple[int, str | None]:
    """Run ``command`` from ``root`` with stdout and stderr into ``log``. Returns (exit code, problem)."""
    exe = shutil.which(command[0], path=None) or (command[0] if os.path.isfile(command[0]) else None)
    if exe is not None:
        exe = os.path.abspath(exe)
    if exe is None:
        log.write_text(f"command not found: {command[0]}\n", encoding="utf-8")
        return EXIT_NOT_FOUND, "command not found"
    with open(log, "wb") as out:
        try:
            proc = subprocess.Popen(
                [exe, *command[1:]],
                cwd=root,
                stdout=out,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            )
        except OSError as exc:
            out.write(f"cannot start the command: {exc}\n".encode("utf-8"))
            return EXIT_NOT_FOUND, "cannot start the command"
        try:
            return proc.wait(timeout=timeout), None
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.wait()
            out.write(f"\ntimed out after {timeout:g} s\n".encode("utf-8"))
            return EXIT_TIMEOUT, f"timed out after {timeout:g} s"


def _tail(log: Path) -> str:
    text = log.read_bytes().decode("utf-8", errors="replace")
    return "\n".join(text.splitlines()[-TAIL_LINES:])


def _append(target: Path, block: str) -> None:
    previous = target.read_bytes().decode("utf-8") if target.is_file() else "# Test execution\n"
    eol = "\r\n" if "\r\n" in previous else "\n"
    if not previous.endswith(("\n", "\r\n")):
        previous += eol
    atomic_write_text(target, previous + block.replace("\n", eol))


def run_tests(
    cwd: Path,
    command: list[str],
    timeout: float = DEFAULT_TIMEOUT,
    out: Callable[[str], None] = print,
) -> int:
    """Run ``command`` from the project root and record the outcome; returns the command's exit code."""
    root = cycle.find_project_root(cwd)
    task_list = cycle.find_active_task_list(root)
    target = task_list.parent / "TEST_EXECUTION.md" if task_list else None
    log_dir = root.joinpath(*LOG_DIR) if task_list else Path(tempfile.mkdtemp(prefix="limet-tests-"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"run-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}.log"

    started = time.monotonic()
    code, problem = _execute(command, root, log, timeout)
    seconds = time.monotonic() - started
    stamp = f"{datetime.now():%Y-%m-%d %H:%M}"
    verdict = "OK" if code == 0 else "FAIL"
    summary = f"Test outcome: {verdict} (exit {code}, {seconds:.1f} s)"
    if problem:
        summary += f" - {problem}"

    kept: Path | None = None
    if code == 0:
        log.unlink(missing_ok=True)
    elif task_list:
        kept = log_dir / "raw.log"
        os.replace(log, kept)
    block_lines = ["\n## Test outcome\n", f"Test outcome: {verdict} {stamp} (exit {code})", f"Command: `{' '.join(command)}`"]
    if kept:
        block_lines += [f"Raw log: `{kept}`", f"Last {TAIL_LINES} lines:", "```", _tail(kept), "```"]
    out(summary)
    if target is None:
        out("No active cycle: nothing was written.")
        if code != 0:
            out(_tail(log))
        shutil.rmtree(log_dir, ignore_errors=True)
        return code
    _append(target, "\n".join(block_lines) + "\n")
    out(f"Recorded in {target}")
    if kept:
        out(f"Raw log kept at {kept}")
    return code


def main(argv: list[str], cwd: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="limet.py run-tests", add_help=True)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds before the command is killed")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- <command and arguments>")
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or args.timeout <= 0:
        print("usage: limet.py run-tests [--timeout SECONDS] -- <command> [arguments...]", file=sys.stderr)
        return EXIT_USAGE
    return run_tests(Path(cwd or os.getcwd()), command, args.timeout)
