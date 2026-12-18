import sys

sys.dont_write_bytecode = True  # before any local import

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from limet2 import cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(cli.trampoline(sys.argv[1:]))
