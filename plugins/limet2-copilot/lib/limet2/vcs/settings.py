"""VCS settings: configuration of one project, URL rules and token resolution (VCS-A1…A4).

Nothing here opens a socket. The token is held in the settings object only and is hidden from
``repr``; callers must never print it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

from limet2 import registry, secrets as secrets_mod

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
FORBIDDEN_TOKEN_ENV = ("GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN")
GITHUB_DEFAULT_API = "https://api.github.com"
GITLAB_DEFAULT_API = "https://gitlab.com/api/v4"
DEFAULT_TOKEN_ENV = {"github": "LIMET2_GITHUB_TOKEN", "gitlab": "LIMET2_GITLAB_TOKEN"}
PROVIDERS = ("github", "github-enterprise", "gitlab", "gitlab-self-managed")


class VcsError(Exception):
    """A VCS problem, always with what happened, why and how to fix it (VCS-A5)."""

    def __init__(self, errore: str, causa: str = "", rimedio: str = "", status: int | None = None):
        super().__init__(errore)
        self.errore = errore
        self.causa = causa
        self.rimedio = rimedio
        self.status = status

    def as_dict(self) -> dict[str, str]:
        return {"errore": self.errore, "causa": self.causa, "rimedio": self.rimedio}


def family(provider: str) -> str:
    """``github`` or ``gitlab``, whatever the hosting flavour."""
    return "github" if provider.startswith("github") else "gitlab"


@dataclass(frozen=True)
class VcsSettings:
    slug: str
    provider: str
    api_url: str
    repo: str
    default_branch: str
    mode: str
    labels: tuple[str, ...]
    sync_tasks: bool
    ca_file: str
    timeout: int
    token_env: str
    token: str = field(repr=False, default="")

    @property
    def family(self) -> str:
        return family(self.provider)

    @property
    def host(self) -> str:
        return urlparse(self.api_url).hostname or ""

    @property
    def can_write(self) -> bool:
        return self.mode == "write"


def _get(entry: Mapping[str, Any], key: str, default: Any) -> Any:
    sub = entry.get("vcs")
    name = key.split(".", 1)[1]
    if isinstance(sub, Mapping) and name in sub:
        return sub[name]
    return entry.get(key, default)


def normalize_api_url(provider: str, api_url: str) -> str:
    """Complete the API base of a self-hosted server given as a bare host URL."""
    url = (api_url or "").strip().rstrip("/")
    if provider == "gitlab" and url in ("", GITHUB_DEFAULT_API):
        return GITLAB_DEFAULT_API
    if provider == "github" and url == "":
        return GITHUB_DEFAULT_API
    if provider in ("github-enterprise", "gitlab-self-managed"):
        if url in ("", GITHUB_DEFAULT_API, GITLAB_DEFAULT_API):
            raise VcsError(
                "vcs.api_url is required for a self-hosted server",
                f"the provider is {provider} but the API address is missing",
                "set vcs.api_url to https://HOST (the API path is added) in Settings > Remote repositories",
            )
        if urlparse(url).path in ("", "/"):
            url += "/api/v3" if provider == "github-enterprise" else "/api/v4"
    return url


def check_url(url: str) -> None:
    """https always; http only toward loopback hosts (question 5 of the 0006 proposal)."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme == "https" and host:
        return
    if parsed.scheme == "http" and host in LOOPBACK_HOSTS:
        return
    raise VcsError(
        "the API address must use https",
        f"{url or '(empty)'} is not allowed: a token would travel unencrypted",
        "use an https:// address (http:// is accepted only for 127.0.0.1, localhost and ::1)",
    )


def resolve_token(home: Path, slug: str, token_env: str) -> str:
    value = os.environ.get(token_env, "")
    if value:
        return value
    return secrets_mod.resolve_for_runtime(home, secrets_mod.project_keys(slug)[1]) or ""


def load(home: Path, slug: str, *, need_token: bool = True) -> VcsSettings:
    """Settings of one registered project. Raises ``VcsError`` when VCS is off or misconfigured."""
    entry = registry.load(home).get(slug)
    if entry is None:
        raise VcsError(f"project {slug} is not registered", "", "register it with `limet.py init` or the dashboard")
    return from_entry(home, slug, entry, need_token=need_token)


def from_entry(home: Path, slug: str, entry: Mapping[str, Any], *, need_token: bool = True) -> VcsSettings:
    if _get(entry, "vcs.enabled", False) is not True:
        raise VcsError(
            "VCS is disabled for this project",
            "vcs.enabled is false, so no remote call is made",
            "turn it on in Settings > Remote repositories if you want it",
        )
    provider = str(_get(entry, "vcs.provider", "github"))
    if provider not in PROVIDERS:
        raise VcsError(f"unknown vcs.provider: {provider}", "", f"use one of {', '.join(PROVIDERS)}")
    api_url = normalize_api_url(provider, str(_get(entry, "vcs.api_url", "")))
    check_url(api_url)
    repo = str(_get(entry, "vcs.repo", "")).strip().strip("/")
    if not repo or "/" not in repo:
        raise VcsError("vcs.repo is missing or not in the form owner/name", "", "set vcs.repo, for example acme/widgets")
    token_env = str(_get(entry, "vcs.token_env", "") or DEFAULT_TOKEN_ENV[family(provider)])
    if family(provider) == "gitlab" and token_env == DEFAULT_TOKEN_ENV["github"]:
        token_env = DEFAULT_TOKEN_ENV["gitlab"]
    if token_env.upper() in FORBIDDEN_TOKEN_ENV:
        raise VcsError(
            f"vcs.token_env cannot be {token_env}",
            "that variable is also used to sign in to Copilot CLI or gh",
            "use a dedicated variable such as LIMET2_GITHUB_TOKEN",
        )
    ca_file = str(_get(entry, "vcs.ca_file", "") or "")
    if ca_file and not Path(ca_file).is_file():
        raise VcsError("vcs.ca_file does not exist", ca_file, "fix the path or clear the field")
    token = resolve_token(home, slug, token_env)
    if need_token and not token:
        raise VcsError(
            "no VCS token found",
            f"the variable {token_env} is empty and no token is stored for {slug}",
            f"set {token_env} or store the token in Settings > Remote repositories",
        )
    labels = _get(entry, "vcs.labels", ["bug"])
    return VcsSettings(
        slug=slug,
        provider=provider,
        api_url=api_url,
        repo=repo,
        default_branch=str(_get(entry, "vcs.default_branch", "") or ""),
        mode="write" if _get(entry, "vcs.mode", "read") == "write" else "read",
        labels=tuple(str(x) for x in labels) if isinstance(labels, (list, tuple)) else ("bug",),
        sync_tasks=_get(entry, "vcs.sync_tasks", False) is True,
        ca_file=ca_file,
        timeout=int(_get(entry, "vcs.timeout_seconds", 20) or 20),
        token_env=token_env,
        token=token,
    )


def token_env_warning(token_env: str) -> str | None:
    """Message when ``token_env`` is a login variable of Copilot CLI or gh (VRK-05)."""
    if token_env.upper() in FORBIDDEN_TOKEN_ENV:
        return f"{token_env} is a sign-in variable of Copilot CLI or gh: use a dedicated one (for example LIMET2_GITHUB_TOKEN)"
    return None
