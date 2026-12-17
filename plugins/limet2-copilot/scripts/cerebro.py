import sys

sys.dont_write_bytecode = True  # before any local import

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from limet2 import launcher  # noqa: E402

if __name__ == "__main__":
    sys.exit(launcher.script_main("limet2.cerebro_cli", sys.argv[1:]))
