"""Atomic file writes shared by config, registry and secrets (CD-04, CD-06).

Standard library only.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Callable


def atomic_write_text(path: Path, text: str, prepare: Callable[[Path], None] | None = None) -> None:
    """Write ``text`` to ``path`` through a temporary file and a rename.

    The temporary file lives in the same folder, so ``os.replace`` stays on one
    volume. If anything fails, the original file is untouched and the temporary
    file is removed.

    ``prepare`` is called with the still empty temporary file, before any content
    is written (secrets use it to restrict permissions first).
    """
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        if prepare is not None:
            os.close(fd)
            prepare(tmp)
            fd = os.open(tmp, os.O_WRONLY | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _replace_with_retry(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _replace_with_retry(tmp: Path, path: Path, attempts: int = 5) -> None:
    """``os.replace`` retried briefly: on Windows a scanner can hold the file for a moment."""
    for attempt in range(attempts):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05 * (attempt + 1))
