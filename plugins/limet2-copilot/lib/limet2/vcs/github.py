"""GitHub / GitHub Enterprise Server REST backend (VCS-B, VCS-C).

Every method returns small normalized dictionaries, never the raw JSON (VSR-11).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from limet2.vcs.client import Client
from limet2.vcs.settings import VcsError, VcsSettings

MAX_PATCH = 4000


class GitHub:
    name = "github"
    pr_word = "pull request"

    def __init__(self, client: Client, settings: VcsSettings):
        self.c = client
        self.s = settings
        self.base = f"/repos/{settings.repo}"

    def whoami(self) -> dict[str, Any]:
        data = self.c.get("/user").data or {}
        return {"user": data.get("login", "")}

    def server_version(self) -> str | None:
        if self.s.provider != "github-enterprise":
            return None
        try:
            return (self.c.get("/meta").data or {}).get("installed_version")
        except VcsError:
            return None

    def repo_info(self) -> dict[str, Any]:
        d = self.c.get(self.base).data or {}
        perms = d.get("permissions") or {}
        return {"full_name": d.get("full_name", self.s.repo), "default_branch": d.get("default_branch", ""),
                "private": bool(d.get("private")), "can_push": bool(perms.get("push") or perms.get("admin"))}

    @staticmethod
    def _issue(d: dict[str, Any]) -> dict[str, Any]:
        return {"number": d.get("number"), "title": d.get("title", ""), "state": d.get("state", ""),
                "labels": [x.get("name", "") for x in d.get("labels") or []], "body": d.get("body") or "",
                "author": (d.get("user") or {}).get("login", ""), "url": d.get("html_url", "")}

    def issue_get(self, number: int) -> dict[str, Any]:
        return self._issue(self.c.get(f"{self.base}/issues/{int(number)}").data)

    def issue_create(self, title: str, body: str, labels: list[str]) -> dict[str, Any]:
        payload: dict[str, Any] = {"title": title, "body": body}
        if labels:
            payload["labels"] = labels
        d = self.c.post(f"{self.base}/issues", payload).data
        return {"number": d.get("number"), "url": d.get("html_url", "")}

    def comment(self, kind: str, number: int, body: str) -> dict[str, Any]:
        d = self.c.post(f"{self.base}/issues/{int(number)}/comments", {"body": body}).data
        return {"url": d.get("html_url", "")}

    def branch_exists(self, name: str) -> bool:
        try:
            self.c.get(f"{self.base}/branches/{quote(name, safe='/')}")
            return True
        except VcsError as e:
            if e.status == 404:
                return False
            raise

    @staticmethod
    def _pr(d: dict[str, Any]) -> dict[str, Any]:
        return {"number": d.get("number"), "title": d.get("title", ""), "body": d.get("body") or "",
                "state": d.get("state", ""), "draft": bool(d.get("draft")), "url": d.get("html_url", ""),
                "head": (d.get("head") or {}).get("ref", ""), "base": (d.get("base") or {}).get("ref", "")}

    def pr_list(self, head: str) -> list[dict[str, Any]]:
        owner = self.s.repo.split("/")[0]
        items, _ = self.c.paged(f"{self.base}/pulls", {"state": "open", "head": f"{owner}:{head}"})
        return [self._pr(i) for i in items]

    def pr_get(self, number: int) -> dict[str, Any]:
        return self._pr(self.c.get(f"{self.base}/pulls/{int(number)}").data)

    def pr_create(self, title: str, body: str, head: str, base: str, draft: bool) -> dict[str, Any]:
        try:
            d = self.c.post(f"{self.base}/pulls", {"title": title, "body": body, "head": head, "base": base,
                                                   "draft": draft}).data
        except VcsError as e:
            if e.status == 422 and draft and "draft" in (e.causa or "").lower():
                raise VcsError("draft pull requests are not available here",
                               "this repository is private on a plan without draft pull requests (DEC-63)",
                               "open the pull request by hand or upgrade the plan; nothing was created", 422) from None
            raise
        return self._pr(d)

    def pr_update(self, number: int, title: str | None, body: str | None) -> dict[str, Any]:
        payload = {k: v for k, v in (("title", title), ("body", body)) if v is not None}
        return self._pr(self.c.patch(f"{self.base}/pulls/{int(number)}", payload).data)

    def pr_diff(self, number: int) -> list[dict[str, str]]:
        items, _ = self.c.paged(f"{self.base}/pulls/{int(number)}/files")
        return [{"path": i.get("filename", ""), "patch": (i.get("patch") or "")[:MAX_PATCH]} for i in items]
