"""T93 - fake VCS server and network guard (U747…U756, TST-24)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

import netguard
from fake_vcs import FakeVcs


def call(url, method="GET", token=None, header="Authorization", body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None)
    if token:
        req.add_header(header, f"Bearer {token}" if header == "Authorization" else token)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"null"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null"), dict(e.headers)


@pytest.fixture
def gh():
    with FakeVcs("github") as f:
        yield f


@pytest.fixture
def gl():
    with FakeVcs("gitlab") as f:
        yield f


def test_u747_github_requires_the_token(gh):
    assert call(gh.url + "/user")[0] == 401
    status, data, headers = call(gh.url + "/user", token=gh.token)
    assert status == 200 and data["login"] == "bot"
    assert headers["X-RateLimit-Remaining"] == "4321"


def test_u748_gitlab_uses_private_token_header(gl):
    assert call(gl.url + "/user", token="x", header="PRIVATE-TOKEN")[0] == 401
    assert call(gl.url + "/user", token=gl.token, header="PRIVATE-TOKEN")[0] == 200
    assert call(gl.url + "/user", token=gl.token)[0] == 401


def test_u749_github_issue_roundtrip_and_comment(gh):
    status, data, _ = call(gh.url + "/repos/acme/widgets/issues/7", token=gh.token)
    assert status == 200 and data["labels"] == [{"name": "bug"}]
    status, data, _ = call(gh.url + "/repos/acme/widgets/issues", "POST", gh.token, body={"title": "New", "body": "b"})
    assert status == 201
    assert call(gh.url + f"/repos/acme/widgets/issues/{data['number']}/comments", "POST", gh.token,
                body={"body": "hello"})[0] == 201
    assert gh.comments[-1]["body"] == "hello"


def test_u750_gitlab_project_path_is_encoded(gl):
    url = gl.url + "/projects/acme%2Fwidgets/issues/7"
    status, data, _ = call(url, token=gl.token, header="PRIVATE-TOKEN")
    assert status == 200 and data["iid"] == 7
    assert call(gl.url + "/projects/other%2Frepo", token=gl.token, header="PRIVATE-TOKEN")[0] == 404


def test_u751_injection_is_consumed_in_order(gh):
    gh.inject(503, times=2, method="GET")
    codes = [call(gh.url + "/user", token=gh.token)[0] for _ in range(3)]
    assert codes == [503, 503, 200]


def test_u752_redirect_to_another_host(gh):
    gh.redirect_to = "http://127.0.0.1:1/elsewhere"
    status, _, headers = FakeStatus.raw(gh.url + "/user")
    assert status == 301 and headers["Location"] == "http://127.0.0.1:1/elsewhere"


class FakeStatus:
    @staticmethod
    def raw(url):
        import http.client
        from urllib.parse import urlparse
        p = urlparse(url)
        c = http.client.HTTPConnection(p.hostname, p.port, timeout=5)
        c.request("GET", p.path)
        r = c.getresponse()
        r.read()
        return r.status, None, dict(r.getheaders())


def test_u753_requests_are_recorded_with_headers_and_body(gh):
    call(gh.url + "/repos/acme/widgets/issues", "POST", gh.token, body={"title": "T"})
    req = gh.writes()[0]
    assert req.method == "POST" and req.body == {"title": "T"} and req.headers["authorization"].startswith("Bearer ")


def test_u754_draft_in_private_free_repo_is_rejected(gh):
    gh.private, gh.plan = True, "free"
    status, _, _ = call(gh.url + "/repos/acme/widgets/pulls", "POST", gh.token,
                        body={"title": "T", "head": "feature/x", "base": "main", "draft": True})
    assert status == 422


def test_u755_netguard_refuses_remote_hosts_and_records(monkeypatch):
    guard = netguard.install(monkeypatch)
    with pytest.raises(OSError, match="netguard"):
        urllib.request.urlopen("https://api.github.com/user", timeout=2)
    assert guard.refused and guard.refused[0] == "api.github.com"


def test_u756_netguard_allows_loopback_and_counts_sockets(monkeypatch, gh):
    guard = netguard.install(monkeypatch)
    assert guard.sockets_opened == 0
    assert call(gh.url + "/user", token=gh.token)[0] == 200
    assert guard.sockets_opened >= 1 and guard.refused == []
