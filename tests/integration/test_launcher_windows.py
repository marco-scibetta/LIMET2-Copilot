"""Windows only: the launcher leaves no live child process (I06, ML-03)."""

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from limet2 import home as home_mod
from limet2 import launcher

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")

RADICE = Path(__file__).resolve().parents[2]
LIB = RADICE / "plugins" / "limet2-copilot" / "lib"
STILL_ACTIVE = 259

FIGLIO = textwrap.dedent(
    """
    import os, sys
    with open(sys.argv[1], "w") as f:
        f.write(str(os.getpid()))
    sys.stdin.buffer.read()
    """
)


def _vivo(pid: int) -> bool:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        codice = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(codice))
        return codice.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def _attendi(condizione, secondi=5.0) -> bool:
    fine = time.monotonic() + secondi
    while time.monotonic() < fine:
        if condizione():
            return True
        time.sleep(0.05)
    return condizione()


@pytest.fixture
def avvio(tmp_path):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    figlio = tmp_path / "figlio.py"
    figlio.write_text(FIGLIO, encoding="utf-8")
    pidfile = tmp_path / "pid.txt"
    codice = textwrap.dedent(
        f"""
        import sys
        sys.path.insert(0, {str(LIB)!r})
        from limet2 import launcher
        cmd = [sys.executable, {str(figlio)!r}, {str(pidfile)!r}]
        sys.exit(launcher.main(["launch.py", "cerebro"], plugin_root={str(plugin)!r}, commands={{"cerebro": cmd}}))
        """
    )
    # The environment check needs an installed home: build a minimal one.
    (plugin / "uv.lock").write_bytes(b"lock\n")
    home = tmp_path / "home"
    (home / "venv").mkdir(parents=True)
    (home / "venv" / ".limet2-env.json").write_text(
        json.dumps({"uv_lock_sha256": hashlib.sha256(b"lock\n").hexdigest()}), encoding="utf-8"
    )
    paths = home_mod.paths(home)
    launcher.venv_python(paths).parent.mkdir(parents=True, exist_ok=True)
    launcher.venv_python(paths).write_bytes(b"")
    env = {**os.environ, "LIMET2_HOME": str(home)}
    pids = []

    def lancia():
        p = subprocess.Popen(
            [sys.executable, "-c", codice],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        )  # fmt: skip
        assert _attendi(pidfile.exists)
        assert _attendi(lambda: pidfile.read_text().strip() != "")
        pids.append(int(pidfile.read_text()))
        return p, pids[-1]

    yield lancia
    for pid in pids:
        if _vivo(pid):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)


def _chiudi(p):
    for flusso in (p.stdin, p.stdout, p.stderr):
        try:
            flusso.close()
        except OSError:
            pass


def test_chiusura_normale_di_stdin(avvio):
    p, pid = avvio()
    assert _vivo(pid)
    p.stdin.close()
    assert p.wait(timeout=10) == 0
    assert _attendi(lambda: not _vivo(pid))
    _chiudi(p)


def test_terminazione_brusca_del_launcher(avvio):
    p, pid = avvio()
    p.kill()
    p.wait(timeout=10)
    p.stdin.close()  # the client side of the pipe goes away: the child sees EOF
    assert _attendi(lambda: not _vivo(pid)), "il figlio e' rimasto vivo dopo 5 s"
    _chiudi(p)
