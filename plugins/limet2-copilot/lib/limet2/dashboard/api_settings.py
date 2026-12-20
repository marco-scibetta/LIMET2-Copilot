"""Settings API: read with origin, validate, preview, back up, secrets, tests, export/import (DB-04, API-03…06, 24…26)."""

from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Query, Request

from limet2 import config as config_mod
from limet2 import doctor, home as home_mod, registry, secrets as secrets_mod
from limet2.config_schema import PROJECT_SCHEMA, SCHEMA, Key, check_value, flatten
from limet2.dashboard.errors import ApiError

# section -> (scope, CFG id); "project" sections need ``?project=<slug>``
SECTIONS: dict[str, tuple[str, str]] = {
    "generale": ("global", "CFG-01"),
    "infrastruttura": ("global", "CFG-02"),
    "hook": ("global", "CFG-06"),
    "database": ("project", "CFG-04"),
    "repository": ("project", "CFG-05"),
}
READ_ONLY = frozenset({"general.playground"})
PLAYGROUND_READ_ONLY = frozenset(
    {
        "general.playground",
        "general.dashboard.port",
        "infra.qdrant.managed",
        "infra.qdrant.port",
        "infra.qdrant.url",
    }
)
RE_INDEX_KEYS = frozenset(
    {"infra.ollama.model", "infra.ollama.dim", "cerebro.embedding.document_prefix", "cerebro.embedding.query_prefix"}
)
_BACKUP_ID = re.compile(r"^config-\d{8}-\d{6}(_\d{2})?\.yaml$")
_SECRET_KEY = re.compile(r"^(?:db|vcs)\.([a-z0-9_]+)\.(?:password|token)$")

router = APIRouter()


def _home(request: Request) -> Path:
    return request.app.state.home


def _read_only(home: Path) -> frozenset[str]:
    from limet2 import playground

    return PLAYGROUND_READ_ONLY if playground.is_playground_home(home) else READ_ONLY


def section_keys(section: str) -> tuple[str, dict[str, Key]]:
    if section not in SECTIONS:
        raise ApiError(404, "Sezione sconosciuta", section, "Usa: " + ", ".join(SECTIONS))
    scope, cfg = SECTIONS[section]
    schema = SCHEMA if scope == "global" else PROJECT_SCHEMA
    return scope, {k: spec for k, spec in schema.items() if spec.cfg_id == cfg}


def secret_view(home: Path, key: str) -> dict[str, Any]:
    """The only way a secret is shown: whether it is set, and when."""
    state = secrets_mod.status(home, [key])[key]
    return {"impostato": state.is_set, "aggiornato_il": state.updated}


def _project(request: Request, project: str | None) -> tuple[str, dict[str, Any]]:
    if not project:
        raise ApiError(400, "Serve il parametro project", "", "Aggiungi ?project=<slug>")
    try:
        entry = registry.load(_home(request)).get(project)
    except registry.RegistryError as e:
        raise ApiError(500, "projects.json non leggibile", str(e), "Correggi projects.json") from None
    if entry is None:
        raise ApiError(404, "Progetto sconosciuto", project, "Scegli un progetto registrato")
    return project, entry


def _effective(request: Request, scope: str, keys: dict[str, Key], project: str | None):
    """(stored values, origins, effective values) for the keys of a section."""
    home = _home(request)
    if scope == "global":
        cfg = config_mod.load(home)
        stored = config_mod.file_values(home)
        return stored, dict(cfg.origins), dict(cfg.values)
    _, entry = _project(request, project)
    stored = flatten(entry)
    origins = {k: ("file" if k in stored else "default") for k in keys}
    values = {k: stored.get(k, spec.default_value()) for k, spec in keys.items()}
    return stored, origins, values


@router.get("/api/settings/{section}")
def read_section(section: str, request: Request, project: str | None = None):
    scope, keys = section_keys(section)
    _, origins, values = _effective(request, scope, keys, project)
    home = _home(request)
    fields = []
    for key, spec in keys.items():
        field: dict[str, Any] = {"chiave": key, "tipo": spec.type, "riavvio": spec.restart, "segreto": spec.secret}
        if spec.secret:
            owner = f"{key.split('.')[0]}.{project}.{key.split('.')[1]}" if project else None
            field.update(secret_view(home, owner) if owner else {"impostato": False, "aggiornato_il": None})
        else:
            origin = origins.get(key, "default")
            field.update(
                valore=values[key],
                predefinito=spec.default_value(),
                origine="variabile" if origin == "env" else origin,
                sola_lettura=key in _read_only(home),
            )
            if origin == "env":
                field["variabile"] = config_mod.env_name(key)
        fields.append(field)
    body: dict[str, Any] = {"sezione": section, "cfg": SECTIONS[section][1], "campi": fields}
    if section == "generale":
        body["cartella_dati"] = {"valore": str(home), "origine": "variabile" if os.environ.get("LIMET2_HOME") else "default"}
    return body


def _plan(request: Request, section: str, project: str | None, values: Any):
    """Validate a PUT and work out the changes. Returns everything the writer needs."""
    scope, keys = section_keys(section)
    if not isinstance(values, dict) or not values:
        raise ApiError(422, "Dati non validi", "Serve un oggetto «valori» con almeno una chiave", "Invia {\"valori\": {\"chiave\": valore}}")
    problems = []
    read_only = _read_only(_home(request))
    for key, value in values.items():
        spec = keys.get(key)
        if spec is None:
            problems.append(f"{key}: chiave sconosciuta in questa sezione")
        elif spec.secret:
            problems.append(f"{key}: è un segreto, usa PUT /api/secrets/<chiave>")
        elif key in read_only:
            problems.append(f"{key}: sola lettura")
        else:
            broken = check_value(spec, value)
            if broken:
                problems.append(f"{key}: {broken}")
    if problems:
        raise ApiError(422, "Valori non validi", "; ".join(problems), "Correggi i campi indicati: non è stato scritto nulla")
    stored, origins, _ = _effective(request, scope, keys, project)
    current = {k: stored.get(k, keys[k].default_value()) for k in values}
    changed = {k: v for k, v in values.items() if v != current[k]}
    notes = []
    for key in changed:
        if origins.get(key) == "env":
            notes.append(f"{key}: la variabile {config_mod.env_name(key)} prevale, il valore effettivo non cambia")
    restart = sorted(k for k in changed if keys[k].restart)
    if RE_INDEX_KEYS & set(changed):
        notes.append("serve Re-index force")
    differences = [{"chiave": k, "prima": current[k], "dopo": v} for k, v in sorted(changed.items())]
    return scope, stored, changed, differences, restart, notes


@router.put("/api/settings/{section}")
async def write_section(section: str, request: Request, project: str | None = None, dry_run: int = Query(0)):
    try:
        payload = await request.json()
    except ValueError:
        raise ApiError(422, "Dati non validi", "Il corpo non è JSON", "Invia JSON") from None
    values = payload.get("valori") if isinstance(payload, dict) else None
    return _apply(request, section, project, values, bool(dry_run))


def _apply(request: Request, section: str, project: str | None, values: Any, dry_run: bool) -> dict[str, Any]:
    home = _home(request)
    scope, stored, changed, differences, restart, notes = _plan(request, section, project, values)
    backup = None
    written = False
    if changed and not dry_run:
        if scope == "global":
            made = config_mod.save(home, {**stored, **changed})
            backup = made.name if made else None
        else:
            registry.update(home, project, changed)
        written = True
    return {"differenze": differences, "scritto": written, "backup": backup, "riavvio": restart, "avvisi": notes}


@router.get("/api/vcs/detect")
def vcs_detect(request: Request, project: str | None = None):
    """Suggest provider, address and repository from the git origin. Local only: nothing is saved or contacted."""
    from limet2.vcs import ops

    _, entry = _project(request, project)
    url = ops._git_origin(Path(entry["root"]))
    return {"origine": ops._redact_url(url), "suggerimento": ops.detect_origin(url), "salvato": False}


@router.post("/api/settings/{section}/test")
def test_section(section: str, request: Request, project: str | None = None):
    scope, _ = section_keys(section)
    home = _home(request)
    if section == "repository":
        slug, entry = _project(request, project)
        ctx = doctor.Context(home, home_mod.PLUGIN_DIR, home, os.environ, project)
        check = doctor.check_vcs(ctx, slug, entry)
        if check is None:
            return {"ok": False, "disponibile": True, "messaggio": "L'integrazione con il repository remoto è disattivata per questo progetto", "risultati": []}
        result = {"id": check.id, "stato": check.status, "causa": check.cause, "rimedio": check.remedy}
        return {"ok": check.status in (doctor.OK, doctor.INFO), "disponibile": True, "risultati": [result]}
    if section not in ("infrastruttura", "database"):
        raise ApiError(400, "Questa sezione non ha un test", section, "Il test esiste per infrastruttura, database e repository")
    overrides = getattr(request.app.state, "context_overrides", {})
    ctx = doctor.Context(home, home_mod.PLUGIN_DIR, home, os.environ, project, **overrides)
    config = config_mod.load(home).values
    if section == "infrastruttura":
        checks = [doctor.check_qdrant(ctx, config), doctor.check_ollama(ctx, config)]
    else:
        slug, entry = _project(request, project)
        checks = [doctor.check_db(ctx, slug, entry)]
    results = [{"id": c.id, "stato": c.status, "causa": c.cause, "rimedio": c.remedy} for c in checks]
    return {"ok": all(r["stato"] in (doctor.OK, doctor.INFO) for r in results), "risultati": results}


def _secret_owner(request: Request, key: str) -> None:
    found = _SECRET_KEY.match(key)
    if not found or found.group(1) not in registry.load(_home(request)):
        raise ApiError(422, "Chiave segreto non valida", key, "Usa db.<progetto>.password o vcs.<progetto>.token di un progetto registrato")


@router.put("/api/secrets/{key}")
async def put_secret(key: str, request: Request):
    _secret_owner(request, key)
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    value = payload.get("valore") if isinstance(payload, dict) else None
    try:
        secrets_mod.set(_home(request), key, value)
    except secrets_mod.SecretError as e:
        raise ApiError(422, "Segreto non valido", str(e).replace(str(value), "…") if isinstance(value, str) and value else str(e), "Invia un valore non vuoto") from None
    return secret_view(_home(request), key)


@router.delete("/api/secrets/{key}")
def delete_secret(key: str, request: Request):
    _secret_owner(request, key)
    secrets_mod.remove(_home(request), key)
    return secret_view(_home(request), key)


@router.get("/api/config/export")
def export_config(request: Request):
    from starlette.responses import Response

    text = config_mod._render(config_mod.file_values(_home(request)))
    return Response(text, media_type="application/x-yaml; charset=utf-8")


@router.post("/api/config/import")
async def import_config(request: Request):
    home = _home(request)
    try:
        payload = await request.json()
        data = yaml.safe_load(payload["yaml"]) if isinstance(payload, dict) and isinstance(payload.get("yaml"), str) else None
    except (ValueError, yaml.YAMLError):
        data = None
    if not isinstance(data, dict):
        raise ApiError(422, "YAML non valido", "Serve una mappa di chiavi in «yaml»", "Esporta la configurazione e modifica quel file")
    values = flatten(data)
    secret_keys = [k for k in values if k in SCHEMA and SCHEMA[k].secret]
    if secret_keys:
        raise ApiError(422, "Segreti nel file importato", ", ".join(secret_keys), "Togli i segreti: si impostano solo dalla dashboard")
    try:
        config_mod._validate(values, "import")
    except config_mod.ValidationError as e:
        raise ApiError(422, "Valori non validi", str(e), "Correggi il file: non è stato scritto nulla") from None
    old = config_mod.file_values(home)
    differences = [{"chiave": c.key, "prima": None if c.old is config_mod._MISSING else c.old, "dopo": None if c.new is config_mod._MISSING else c.new} for c in config_mod.diff(old, values)]
    protected = _read_only(home)
    locked = [item["chiave"] for item in differences if item["chiave"] in protected]
    if locked:
        raise ApiError(
            422,
            "Configurazione playground protetta",
            ", ".join(locked),
            "Usa playground reset per ripristinare i valori isolati",
        )
    confirmed = payload.get("conferma") is True
    written = False
    if confirmed and differences:
        try:
            config_mod.save(home, values)
        except config_mod.ConfigError as e:
            raise ApiError(
                422,
                "Configurazione non importabile",
                str(e),
                "Correggi il file: non è stato scritto nulla",
            ) from None
        written = True
    return {"differenze": differences, "scritto": written, "conferma_richiesta": not confirmed}


@router.get("/api/backups")
def list_backups(request: Request):
    items = []
    for path in reversed(config_mod.list_backups(_home(request))):
        stat = path.stat()
        items.append({"id": path.name, "creato": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds"), "byte": stat.st_size})
    return {"backup": items}


@router.post("/api/backups/{backup_id}/restore")
def restore_backup(backup_id: str, request: Request):
    if not _BACKUP_ID.match(backup_id):
        raise ApiError(400, "Identificativo di backup non valido", backup_id, "Usa un id restituito da GET /api/backups")
    home = _home(request)
    if backup_id not in {p.name for p in config_mod.list_backups(home)}:
        raise ApiError(404, "Backup inesistente", backup_id, "Scegli un backup dell'elenco")
    try:
        made = config_mod.restore(home, Path(backup_id))
    except config_mod.ConfigError as e:
        raise ApiError(422, "Backup non ripristinabile", str(e), "Scegli un altro backup") from None
    return {"ripristinato": backup_id, "backup": made.name if made else None}
