"""Regenerate plugins/limet2-copilot/qdrant.lock from a Qdrant GitHub release (TB-07, ST-02).

Development tool only: the lock is never rewritten at install time. Standard library only.

Usage (from the repository root):
    uv run --no-project --no-config --managed-python --python 3.12 tools/update_qdrant_lock.py 1.20.4
    ... tools/update_qdrant_lock.py 1.20.4 --release-file release.json   # offline, saved API answer
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

RELEASE_URL = "https://api.github.com/repos/qdrant/qdrant/releases/tags/v{version}"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "plugins" / "limet2-copilot" / "qdrant.lock"

# Platform key -> asset name. Linux uses the static musl build (DEC-60).
ASSETS = {
    "windows-x86_64": "qdrant-x86_64-pc-windows-msvc.zip",
    "linux-x86_64": "qdrant-x86_64-unknown-linux-musl.tar.gz",
    "linux-aarch64": "qdrant-aarch64-unknown-linux-musl.tar.gz",
    "macos-x86_64": "qdrant-x86_64-apple-darwin.tar.gz",
    "macos-aarch64": "qdrant-aarch64-apple-darwin.tar.gz",
}
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^sha256:([0-9a-f]{64})$")


class LockError(Exception):
    pass


def build_lock(version: str, release: dict) -> dict:
    """Build the lock content from a GitHub release answer. Raises LockError on any gap."""
    if not VERSION_RE.match(version):
        raise LockError(f"versione non valida: {version!r} (atteso X.Y.Z)")
    tag = release.get("tag_name")
    if tag != f"v{version}":
        raise LockError(f"la release è {tag!r}, attesa 'v{version}'")
    digests = {a.get("name"): a.get("digest") for a in release.get("assets", [])}
    assets = {}
    for chiave, nome in ASSETS.items():
        if nome not in digests:
            raise LockError(f"asset mancante nella release: {nome} ({chiave})")
        m = SHA256_RE.match(digests[nome] or "")
        if not m:
            raise LockError(f"digest assente o non sha256 per {nome}: {digests[nome]!r}")
        assets[chiave] = {"name": nome, "sha256": m.group(1)}
    return {"version": version, "assets": assets}


def render(lock: dict) -> str:
    righe = ["{", f'  "version": "{lock["version"]}",', '  "assets": {']
    voci = [
        f'    "{k}": {{ "name": "{v["name"]}", "sha256": "{v["sha256"]}" }}'
        for k, v in lock["assets"].items()
    ]
    righe.append(",\n".join(voci))
    righe += ["  }", "}", ""]
    return "\n".join(righe)


def fetch_release(version: str) -> dict:
    req = urllib.request.Request(
        RELEASE_URL.format(version=version),
        headers={"Accept": "application/vnd.github+json", "User-Agent": "limet2-update-qdrant-lock"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as risposta:
            return json.load(risposta)
    except urllib.error.URLError as e:
        raise LockError(
            f"lettura della release fallita: {e}. "
            "Salva la risposta con `gh api repos/qdrant/qdrant/releases/tags/v<versione>` "
            "e usa --release-file"
        ) from e


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="versione di Qdrant, per esempio 1.20.4")
    parser.add_argument("--release-file", type=Path, help="risposta salvata dell'API, invece della rete")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        if args.release_file:
            release = json.loads(args.release_file.read_text(encoding="utf-8"))
        else:
            release = fetch_release(args.version)
        testo = render(build_lock(args.version, release))
    except (LockError, OSError, json.JSONDecodeError) as e:
        print(f"errore: {e}", file=sys.stderr)
        return 1
    args.output.write_text(testo, encoding="utf-8", newline="\n")
    print(f"scritto {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
