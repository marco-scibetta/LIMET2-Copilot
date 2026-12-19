"""GitLab (gitlab.com and self-managed) REST v4 backend (VCS-B, VCS-C).

Same interface as ``github.GitHub``. Merge request diffs use ``/diffs`` (not the deprecated
``/changes``). Draft status is expressed with the ``Draft: `` title prefix.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from limet2.vcs.client import Client
from limet2.vcs.settings import VcsError, VcsSettings

MAX_PATCH = 4000
DRAFT_PREFIX = "Draft: "
DEVELOPER = 30


class GitLab:
    name = "gitlab"
    pr_word = "merge request"

    def __init__(self, client: Client, settings: VcsSettings):
        self.c = client
        self.s = settings
        self.base = "/projects/" + quote(settings.repo, safe="")

    def whoami(self) -> dict[str, Any]:
        return {"user": (self.c.get("/user").data or {}).get("username", "")}

    def server_version(self) -> str | None:
        try:
            return (self.c.get("/version").data or {}).get("version")
        except VcsError:
            return None

    def repo_info(self) -> dict[str, Any]:
        d = self.c.get(self.base).data or {}
        access = ((d.get("permissions") or {}).get("project_access") or {}).get("access_level") or 0
        group = ((d.get("permissions") or {}).get("group_access") or {}).get("access_level") or 0
        return {"full_name": d.get("path_with_namespace", self.s.repo), "default_branch": d.get("default_branch", ""),
                "private": d.get("visibility") != "public", "can_push": max(access, group) >= DEVELOPER}

    @staticmethod
    def _issue(d: dict[str, Any]) -> dict[str, Any]:
        return {"number": d.get("iid"), "title": d.get("title", ""), "state": d.get("state", ""),
                "labels": [str(x) for x in d.get("labels") or []], "body": d.get("description") or "",
                "author": (d.get("author") or {}).get("username", ""), "url": d.get("web_url", "")}

    def issue_get(self, number: int) -> dict[str, Any]:
        return self._issue(self.c.get(f"{self.base}/issues/{int(number)}").data)

    def issue_create(self, title: str, body: str, labels: list[str]) -> dict[str, Any]:
        payload: dict[str, Any] = {"title": title, "description": body}
        if labels:
            payload["labels"] = ",".join(labels)
        d = self.c.post(f"{self.base}/issues", payload).data
        return {"number": d.get("iid"), "url": d.get("web_url", "")}

    def comment(self, kind: str, number: int, body: str) -> dict[str, Any]:
        part = "merge_requests" if kind == "pr" else "issues"
        self.c.post(f"{self.base}/{part}/{int(number)}/notes", {"body": body})
        return {"url": ""}

    def branch_exists(self, name: str) -> bool:
        try:
            self.c.get(f"{self.base}/repository/branches/{quote(name, safe='')}")
            return True
        except VcsError as e:
            if e.status == 404:
                return False
            raise

    @staticmethod
    def _pr(d: dict[str, Any]) -> dict[str, Any]:
        title = d.get("title", "")
        return {"number": d.get("iid"), "title": title, "body": d.get("description") or "",
                "state": d.get("state", ""), "draft": bool(d.get("draft")) or title.startswith(DRAFT_PREFIX),
                "url": d.get("web_url", ""), "head": d.get("source_branch", ""), "base": d.get("target_branch", "")}

    def pr_list(self, head: str) -> list[dict[str, Any]]:
        items, _ = self.c.paged(f"{self.base}/merge_requests", {"state": "opened", "source_branch": head})
        return [self._pr(i) for i in items]

    def pr_get(self, number: int) -> dict[str, Any]:
        return self._pr(self.c.get(f"{self.base}/merge_requests/{int(number)}").data)

    def pr_create(self, title: str, body: str, head: str, base: str, draft: bool) -> dict[str, Any]:
        if draft and not title.startswith(DRAFT_PREFIX):
            title = DRAFT_PREFIX + title
        d = self.c.post(f"{self.base}/merge_requests", {"title": title, "description": body,
                                                         "source_branch": head, "target_branch": base}).data
        return self._pr(d)

    def pr_update(self, number: int, title: str | None, body: str | None) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if title is not None:
            payload["title"] = title
        if body is not None:
            payload["description"] = body
        return self._pr(self.c.put(f"{self.base}/merge_requests/{int(number)}", payload).data)

    def pr_diff(self, number: int) -> list[dict[str, str]]:
        items, _ = self.c.paged(f"{self.base}/merge_requests/{int(number)}/diffs")
        return [{"path": i.get("new_path", ""), "patch": (i.get("diff") or "")[:MAX_PATCH]} for i in items]
