"""Configuration: read, validate, preview, write and restore ``config.yaml`` (CD-03, CD-04).

Precedence: schema default < ``config.yaml`` < ``LIMET2_*`` variable. Only
``LIMET2_*`` variables are read: ``QDRANT_URL``, ``OLLAMA_URL``, ``PROJECT`` and
``.env`` files have no effect (RF-47, BUG-36).

CLI (setup step S7 and the AMB-02 development home)::

    python -m limet2.config write-defaults --home H [--qdrant-managed yes|no] [--qdrant-url U] [--qdrant-port N]
    python -m limet2.config show --home H
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

import yaml

from limet2 import home as home_mod
from limet2.config_schema import SCHEMA, Key, check_value, flatten, unflatten
from limet2.fsutil import atomic_write_text

ENV_PREFIX = "LIMET2_"
BACKUPS_KEPT = 10
_FILE_HEADER = "# LIMET2-Copilot configuration. Edit it from the dashboard or keep the keys listed in the schema.\n"
_TRUE = ("true", "yes", "1", "on")
_FALSE = ("false", "no", "0", "off")


class ConfigError(Exception):
    """config.yaml cannot be read or restored."""


class ValidationError(ConfigError):
    """A value breaks the schema. Carries the key and the broken rule."""

    def __init__(self, key: str, rule: str, where: str | None = None):
        self.key = key
        self.rule = rule
        self.where = where
        prefix = f"{where}: " if where else ""
        super().__init__(f"{prefix}{key}: {rule}")


@dataclass(frozen=True)
class Config:
    """Effective values and where each one comes from (``default``, ``file`` or ``env``)."""

    values: dict[str, Any]
    origins: dict[str, str] = field(default_factory=dict)

    def __getitem__(self, key: str) -> Any:
        return self.values[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)


_MISSING = object()


@dataclass(frozen=True)
class Change:
    key: str
    old: Any
    new: Any

    def __str__(self) -> str:
        return f"{self.key}: {_show(self.old)} → {_show(self.new)}"


def _show(value: Any) -> str:
    return "(assente)" if value is _MISSING else json.dumps(value, ensure_ascii=False)


def env_name(key: str) -> str:
    """``infra.qdrant.url`` -> ``LIMET2_INFRA__QDRANT__URL`` (DC-04)."""
    return ENV_PREFIX + key.upper().replace(".", "__")


def defaults() -> dict[str, Any]:
    return {k: spec.default_value() for k, spec in SCHEMA.items()}


def _validate(values: Mapping[str, Any], where: str, lines: Mapping[str, int] | None = None) -> None:
    for key, value in values.items():
        loc = f"{where}:{lines[key]}" if lines and key in lines else where
        spec = SCHEMA.get(key)
        if spec is None:
            raise ValidationError(key, "chiave sconosciuta", loc)
        broken = check_value(spec, value)
        if broken:
            raise ValidationError(key, broken, loc)


def _leaf_lines(node: yaml.Node, prefix: str = "") -> dict[str, int]:
    lines: dict[str, int] = {}
    if isinstance(node, yaml.MappingNode):
        for k_node, v_node in node.value:
            key = f"{prefix}{k_node.value}"
            if isinstance(v_node, yaml.MappingNode):
                lines.update(_leaf_lines(v_node, key + "."))
            else:
                lines[key] = k_node.start_mark.line + 1
    return lines


def _read_file(path: Path) -> tuple[dict[str, Any], dict[str, int]]:
    """Return the flat values of a config file and the line of each key."""
    if not path.exists():
        return {}, {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"{path.name}: file non leggibile: {e}") from e
    try:
        data = yaml.safe_load(text)
        node = yaml.compose(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        line = f"{path.name}:{mark.line + 1}" if mark else path.name
        problem = getattr(e, "problem", None) or str(e)
        raise ConfigError(f"{line}: YAML non valido: {problem}") from e
    if data is None:
        return {}, {}
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}:1: la radice deve essere una mappa di chiavi")
    values = flatten(data)
    lines = _leaf_lines(node) if node is not None else {}
    _validate(values, path.name, lines)
    return values, lines


def _coerce_env(key: str, spec: Key, text: str) -> Any:
    name = env_name(key)
    low = text.strip().lower()
    if spec.type == "bool":
        if low in _TRUE:
            return True
        if low in _FALSE:
            return False
        raise ValidationError(key, "valore sì/no (true o false)", name)
    if spec.type == "int":
        try:
            return int(text.strip())
        except ValueError:
            raise ValidationError(key, "numero intero", name) from None
    return text


def file_values(home: Path) -> dict[str, Any]:
    """The flat values stored in ``config.yaml`` (no defaults, no variables)."""
    return _read_file(home_mod.paths(home).config)[0]


def load(home: Path) -> Config:
    """Return the effective configuration of ``home``."""
    p = home_mod.paths(home)
    from_file, _ = _read_file(p.config)

    values = defaults()
    origins = {k: "default" for k in values}
    for key, value in from_file.items():
        values[key] = value
        origins[key] = "file"
    for key, spec in SCHEMA.items():
        text = os.environ.get(env_name(key), "")
        if not text.strip():
            continue
        value = _coerce_env(key, spec, text)
        broken = check_value(spec, value)
        if broken:
            raise ValidationError(key, broken, env_name(key))
        values[key] = value
        origins[key] = "env"
    try:
        from limet2 import playground

        playground.validate_playground_config(
            home,
            values,
            allow_initializing=True,
        )
    except playground.PlaygroundError as e:
        raise ConfigError(str(e)) from None
    return Config(values, origins)


def diff(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[Change]:
    """Differences between two flat (or nested) value maps, sorted by key."""
    a, b = flatten(old), flatten(new)
    return [
        Change(k, a.get(k, _MISSING), b.get(k, _MISSING)) for k in sorted(set(a) | set(b)) if a.get(k, _MISSING) != b.get(k, _MISSING)
    ]


def list_backups(home: Path) -> list[Path]:
    """Backups of ``config.yaml``, oldest first."""
    folder = home_mod.paths(home).backups
    if not folder.is_dir():
        return []
    return sorted(folder.glob("config-*.yaml"), key=lambda f: f.name)


def _new_backup_path(folder: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = folder / f"config-{stamp}.yaml"
    n = 0
    while candidate.exists():
        n += 1
        candidate = folder / f"config-{stamp}_{n:02d}.yaml"
    return candidate


def _render(values: Mapping[str, Any]) -> str:
    order = {k: i for i, k in enumerate(SCHEMA)}
    ordered = {k: values[k] for k in sorted(values, key=order.__getitem__)}
    body = yaml.safe_dump(unflatten(ordered), sort_keys=False, allow_unicode=True, default_flow_style=False)
    return _FILE_HEADER + body


def save(home: Path, new: Mapping[str, Any]) -> Path | None:
    """Validate ``new``, back up the current file and replace it atomically.

    ``new`` holds the keys to store in ``config.yaml`` (flat or nested).
    Returns the backup path, or None if there was no file to back up.
    Nothing is written if validation fails.
    """
    values = flatten(new)
    _validate(values, "config.yaml")
    effective = defaults()
    effective.update(values)
    try:
        from limet2 import playground

        playground.validate_playground_config_write(home, effective)
    except playground.PlaygroundError as e:
        raise ConfigError(str(e)) from None

    p = home_mod.paths(home)
    p.home.mkdir(parents=True, exist_ok=True)
    backup = None
    if p.config.exists():
        p.backups.mkdir(exist_ok=True)
        backup = _new_backup_path(p.backups)
        shutil.copy2(p.config, backup)
    atomic_write_text(p.config, _render(values))
    for old in list_backups(home)[:-BACKUPS_KEPT]:
        old.unlink(missing_ok=True)
    return backup


def restore(home: Path, backup: Path) -> Path | None:
    """Restore a backup of ``backups/``. It goes through ``save``, so it is validated and backed up too."""
    folder = home_mod.paths(home).backups.resolve()
    source = Path(backup)
    if not source.is_absolute():
        source = folder / source
    if folder not in source.resolve().parents:
        raise ConfigError(f"{backup}: il backup deve stare in {folder}")
    if not source.is_file():
        raise ConfigError(f"{backup}: backup inesistente")
    values, _ = _read_file(source)
    return save(home, values)


def write_defaults(
    home: Path,
    qdrant_managed: bool | None = None,
    qdrant_url: str | None = None,
    qdrant_port: int | None = None,
) -> bool:
    """Write ``config.yaml`` with the defaults only if it is missing (DC-07, DC-15).

    Returns True if the file was written. An existing file is never touched,
    but a malformed one raises ConfigError.
    """
    p = home_mod.paths(home)
    if p.config.exists():
        _read_file(p.config)
        return False
    values = defaults()
    if qdrant_managed is not None:
        values["infra.qdrant.managed"] = qdrant_managed
    if qdrant_port is not None:
        values["infra.qdrant.port"] = qdrant_port
        values["infra.qdrant.url"] = f"http://127.0.0.1:{qdrant_port}"
    if qdrant_url is not None:
        values["infra.qdrant.url"] = qdrant_url
    if qdrant_managed is False and qdrant_url is None:
        raise ConfigError("con un Qdrant esterno (managed no) serve --qdrant-url")
    save(home, values)
    return True


def _yes_no(text: str) -> bool:
    low = text.lower()
    if low in ("yes", "y", "true", "1"):
        return True
    if low in ("no", "n", "false", "0"):
        return False
    raise argparse.ArgumentTypeError("usa yes o no")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m limet2.config")
    sub = parser.add_subparsers(dest="command", required=True)
    wd = sub.add_parser("write-defaults", help="scrive config.yaml con i default se manca")
    wd.add_argument("--home", required=True)
    wd.add_argument("--qdrant-managed", type=_yes_no)
    wd.add_argument("--qdrant-url")
    wd.add_argument("--qdrant-port", type=int)
    show = sub.add_parser("show", help="mostra i valori effettivi con l'origine, senza segreti")
    show.add_argument("--home", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    home = Path(args.home)
    if not home.is_absolute():
        print(f"errore: --home deve essere un percorso assoluto: {args.home}", file=sys.stderr)
        return 2
    try:
        if args.command == "write-defaults":
            written = write_defaults(home, args.qdrant_managed, args.qdrant_url, args.qdrant_port)
            print("config.yaml scritto con i default" if written else "config.yaml già presente: non modificato")
        else:
            cfg = load(home)
            for key, spec in SCHEMA.items():
                if not spec.secret:
                    print(f"{key} = {json.dumps(cfg[key], ensure_ascii=False)}  [{cfg.origins[key]}]")
    except ConfigError as e:
        print(f"errore: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
