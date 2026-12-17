import sys

sys.dont_write_bytecode = True  # before any local import: the child variable is too late for this process

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from limet2 import launcher  # noqa: E402

if __name__ == "__main__":
    sys.exit(launcher.main(sys.argv))
