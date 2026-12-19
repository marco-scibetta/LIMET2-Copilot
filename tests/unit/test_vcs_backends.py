"""T96/T97 - GitHub and GitLab backends against the fake server (U802…U835)."""

from __future__ import annotations

import pytest

from fake_vcs import FakeVcs
from limet2.vcs import client as client_mod
from limet2.vcs.github import GitHub
from limet2.vcs.gitlab import GitLab
from limet2.vcs.settings import VcsError, VcsSettings


def build(fake: FakeVcs, provider: str | None = None):
    provider = provider or fake.provider
    s = VcsSettings(slug="p", provider=provider, api_url=fake.url, repo=fake.repo, default_branch="main", mode="write",
                    labels=("bug",), sync_tasks=False, ca_file="", timeout=3, token_env="X", token=fake.token)
    c = client_mod.Client(s, sleep=lambda x: None, write_gap=0)
    return (GitHub if provider.startswith("github") else GitLab)(c, s)


@pytest.fixture(params=["github", "gitlab"])
def pair(request):
    with FakeVcs(request.param) as f:
        yield f, build(f)


@pytest.fixture
def gh():
    with FakeVcs("github") as f:
        yield f, build(f)


@pytest.fixture
def gl():
    with FakeVcs("gitlab") as f:
        yield f, build(f)


def test_u802_whoami_and_repo_info(pair):
    fake, b = pair
    assert b.whoami() == {"user": "bot"}
    info = b.repo_info()
    assert info == {"full_name": "acme/widgets", "default_branch": "main", "private": False, "can_push": True}


def test_u803_read_only_token_cannot_push(pair):
    fake, b = pair
    fake.can_push = False
    assert b.repo_info()["can_push"] is False


def test_u804_private_flag(pair):
    fake, b = pair
    fake.private = True
    assert b.repo_info()["private"] is True


def test_u805_issue_get_is_normalized_and_has_no_raw_json(pair):
    fake, b = pair
    issue = b.issue_get(7)
    assert issue["number"] == 7 and issue["title"] == "Crash on save" and issue["labels"] == ["bug"]
    assert issue["body"].startswith("Steps:") and issue["author"] == "alice"
    assert set(issue) == {"number", "title", "state", "labels", "body", "author", "url"}


def test_u806_issue_get_missing_is_404(pair):
    fake, b = pair
    with pytest.raises(VcsError) as e:
        b.issue_get(999)
    assert e.value.status == 404


def test_u807_issue_create_sends_labels_and_returns_number(pair):
    fake, b = pair
    out = b.issue_create("Title", "Body", ["bug", "ui"])
    assert out["number"] > 100 and "example.test" in out["url"]
    sent = fake.writes()[0].body
    assert sent["title"] == "Title"
    assert (sent["labels"] == ["bug", "ui"]) if fake.provider == "github" else (sent["labels"] == "bug,ui")


def test_u808_issue_create_without_labels_omits_field(pair):
    fake, b = pair
    b.issue_create("T", "B", [])
    assert "labels" not in fake.writes()[0].body


def test_u809_issue_comment(pair):
    fake, b = pair
    b.comment("issue", 7, "done")
    assert fake.comments == [{"on": 7, "body": "done"}]


def test_u810_branch_exists_true_false_and_slash(pair):
    fake, b = pair
    assert b.branch_exists("feature/x") is True
    assert b.branch_exists("nope") is False


def test_u811_branch_check_propagates_other_errors(pair):
    fake, b = pair
    fake.inject(403, times=1, method="GET", contains="branches")
    with pytest.raises(VcsError, match="permission"):
        b.branch_exists("main")


def test_u812_pr_create_and_list(pair):
    fake, b = pair
    assert b.pr_list("feature/x") == []
    pr = b.pr_create("Add x", "Body", "feature/x", "main", True)
    assert pr["draft"] is True and pr["head"] == "feature/x" and pr["base"] == "main" and pr["number"] > 100
    listed = b.pr_list("feature/x")
    assert [p["number"] for p in listed] == [pr["number"]]
    assert b.pr_list("other") == []


def test_u813_github_draft_flag(gh):
    fake, b = gh
    b.pr_create("Add x", "B", "feature/x", "main", True)
    assert fake.writes()[0].body["draft"] is True
    b.pr_create("Add y", "B", "feature/x", "main", False)
    assert fake.writes()[1].body["draft"] is False


def test_u814_gitlab_draft_prefix_once(gl):
    fake, b = gl
    b.pr_create("Add x", "B", "feature/x", "main", True)
    b.pr_create("Draft: Add y", "B", "feature/x", "main", True)
    b.pr_create("Add z", "B", "feature/x", "main", False)
    titles = [w.body["title"] for w in fake.writes()]
    assert titles == ["Draft: Add x", "Draft: Add y", "Add z"]
    assert fake.writes()[0].body["source_branch"] == "feature/x"


def test_u815_pr_update_changes_only_given_fields(pair):
    fake, b = pair
    pr = b.pr_create("Old", "Old body", "feature/x", "main", True)
    out = b.pr_update(pr["number"], None, "New body")
    assert out["body"] == "New body" and out["title"].endswith("Old")
    body = fake.writes()[-1].body
    assert "title" not in body


def test_u816_pr_get_and_missing(pair):
    fake, b = pair
    pr = b.pr_create("T", "B", "feature/x", "main", False)
    assert b.pr_get(pr["number"])["title"] == "T"
    with pytest.raises(VcsError) as e:
        b.pr_get(5)
    assert e.value.status == 404


def test_u817_pr_diff_is_truncated_and_named(pair):
    fake, b = pair
    pr = b.pr_create("T", "B", "feature/x", "main", False)
    diff = b.pr_diff(pr["number"])
    assert diff == [{"path": "a.py", "patch": "@@ -1 +1 @@\n-a\n+b"}]


def test_u818_gitlab_uses_diffs_endpoint_not_changes(gl):
    fake, b = gl
    pr = b.pr_create("T", "B", "feature/x", "main", False)
    b.pr_diff(pr["number"])
    paths = [r.path for r in fake.requests]
    assert any(p.endswith("/diffs") for p in paths) and not any("/changes" in p for p in paths)


def test_u819_gitlab_project_path_is_url_encoded(gl):
    fake, b = gl
    b.repo_info()
    assert fake.requests[0].path.endswith("/projects/acme%2Fwidgets")


def test_u820_pr_comment_goes_to_the_right_resource(pair):
    fake, b = pair
    pr = b.pr_create("T", "B", "feature/x", "main", False)
    b.comment("pr", pr["number"], "looks fine")
    assert fake.comments[-1] == {"on": pr["number"], "body": "looks fine"}
    assert any("merge_requests" in r.path or "/issues/" in r.path for r in fake.writes()[1:])


def test_u821_github_draft_unsupported_on_free_private_repo(gh):
    fake, b = gh
    fake.private, fake.plan = True, "free"
    with pytest.raises(VcsError, match="draft pull requests are not available") as e:
        b.pr_create("T", "B", "feature/x", "main", True)
    assert e.value.status == 422 and fake.pulls == {}


def test_u822_github_other_422_is_not_rewritten(gh):
    fake, b = gh
    with pytest.raises(VcsError, match="refused the request") as e:
        b.pr_create("T", "B", "missing-branch", "main", False)
    assert "draft pull requests" not in e.value.errore


def test_u823_github_server_version_only_for_enterprise(gh):
    fake, b = gh
    assert b.server_version() is None
    ghe = build(fake, "github-enterprise")
    assert ghe.server_version() == "3.12.0"


def test_u824_gitlab_server_version(gl):
    fake, b = gl
    assert b.server_version() == "3.12.0"


def test_u825_version_failure_is_not_fatal(gl):
    fake, b = gl
    fake.inject(404, times=1, contains="/version")
    assert b.server_version() is None


def test_u826_gitlab_group_access_counts_for_push(gl):
    fake, b = gl
    fake.can_push = False
    assert b.repo_info()["can_push"] is False
    fake.can_push = True
    assert b.repo_info()["can_push"] is True


def test_u827_numbers_are_forced_to_integers(pair):
    fake, b = pair
    with pytest.raises(ValueError):
        b.issue_get("7/../../user")


def test_u828_gitlab_pr_draft_detected_from_prefix(gl):
    fake, b = gl
    b.pr_create("Add", "B", "feature/x", "main", True)
    assert b.pr_list("feature/x")[0]["draft"] is True


def test_u829_pr_list_ignores_closed(pair):
    fake, b = pair
    pr = b.pr_create("T", "B", "feature/x", "main", False)
    fake.pulls[pr["number"]]["state"] = "closed"
    assert b.pr_list("feature/x") == []
