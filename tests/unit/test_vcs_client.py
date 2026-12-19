"""T95 - VCS HTTP client (U777…U800): retries, redirects, errors, redaction, pagination."""

from __future__ import annotations

import ssl

import pytest

import netguard
from fake_vcs import FakeVcs
from limet2.vcs import client as client_mod
from limet2.vcs.settings import VcsError, VcsSettings

TOKEN = "tok-secret-123"


def make(fake: FakeVcs, **over) -> client_mod.Client:
    kw = dict(slug="p", provider=fake.provider, api_url=fake.url, repo=fake.repo, default_branch="", mode="write",
              labels=("bug",), sync_tasks=False, ca_file="", timeout=3,
              token_env="LIMET2_GITHUB_TOKEN", token=fake.token)
    kw.update(over)
    sleeps: list[float] = []
    c = client_mod.Client(VcsSettings(**kw), sleep=sleeps.append)
    c.sleeps = sleeps
    return c


@pytest.fixture
def gh():
    with FakeVcs("github") as f:
        yield f


@pytest.fixture
def gl():
    with FakeVcs("gitlab") as f:
        yield f


def test_u777_github_headers(gh):
    c = make(gh)
    assert c.get("/user").data["login"] == "bot"
    h = gh.requests[0].headers
    assert h["authorization"] == f"Bearer {TOKEN}" and h["x-github-api-version"] == "2022-11-28"
    assert h["user-agent"] == "limet2-copilot-vcs" and "github" in h["accept"]
    assert c.rate_remaining == "4321"


def test_u778_gitlab_uses_private_token_only(gl):
    c = make(gl, provider="gitlab")
    assert c.get("/user").data["username"] == "bot"
    h = gl.requests[0].headers
    assert h["private-token"] == TOKEN and "authorization" not in h and c.rate_remaining == "4321"


def test_u779_get_retries_5xx_then_succeeds(gh):
    gh.inject(503, times=2, method="GET")
    c = make(gh)
    assert c.get("/user").status == 200
    assert c.sleeps == [1.0, 2.0] and len(gh.requests) == 3


def test_u780_get_gives_up_after_three_attempts(gh):
    gh.inject(500, times=5, method="GET")
    c = make(gh)
    with pytest.raises(VcsError, match="server failed"):
        c.get("/user")
    assert len(gh.requests) == 3


def test_u781_post_is_never_retried(gh):
    gh.inject(503, times=3, method="POST")
    c = make(gh)
    with pytest.raises(VcsError):
        c.post("/repos/acme/widgets/issues", {"title": "t"})
    assert len(gh.requests) == 1 and c.sleeps == []


def test_u782_429_waits_retry_after_then_succeeds(gh):
    gh.inject(429, times=1, method="GET", headers={"Retry-After": "7"})
    c = make(gh)
    assert c.get("/user").status == 200
    assert c.sleeps == [7.0]


def test_u783_rate_limit_wait_over_60_seconds_is_not_waited(gh):
    gh.inject(429, times=1, method="GET", headers={"Retry-After": "600"})
    c = make(gh)
    with pytest.raises(VcsError, match="rate limit"):
        c.get("/user")
    assert c.sleeps == [] and len(gh.requests) == 1


def test_u784_403_with_remaining_zero_is_a_rate_limit(gh):
    gh.inject(403, times=3, method="GET", headers={"X-RateLimit-Remaining": "0"})
    c = make(gh)
    with pytest.raises(VcsError, match="rate limit"):
        c.get("/user")


def test_u785_403_without_limit_is_permission_and_not_retried(gh):
    gh.inject(403, times=1, method="GET")
    c = make(gh)
    with pytest.raises(VcsError, match="permission") as e:
        c.get("/user")
    assert e.value.status == 403 and len(gh.requests) == 1


@pytest.mark.parametrize("status,words", [(401, "rejected the token"), (404, "not found"), (410, "gone"),
                                          (422, "refused the request")])
def test_u786_error_mapping_has_cause_and_remedy(gh, status, words):
    gh.inject(status, times=1, method="GET")
    c = make(gh)
    with pytest.raises(VcsError, match=words) as e:
        c.get("/user")
    assert e.value.rimedio and e.value.status == status
    assert set(e.value.as_dict()) == {"errore", "causa", "rimedio"}


def test_u787_token_is_redacted_from_server_messages(gh):
    gh.inject(422, times=1, method="GET")
    gh._injections[0].status = 422
    c = make(gh)
    original = c._server_message
    out = original(b'{"message": "bad token tok-secret-123 here"}')
    assert TOKEN not in out and "***" in out


def test_u788_redact_helper():
    assert client_mod.redact(f"a {TOKEN} b {TOKEN}", TOKEN) == "a *** b ***"
    assert client_mod.redact("abc", "") == "abc"


def test_u789_redirect_to_another_host_is_refused_and_token_not_sent(gh):
    with FakeVcs("github") as other:
        gh.redirect_to = other.host_url + "/api/v3/user"
        c = make(gh)
        with pytest.raises(VcsError, match="moved") as e:
            c.get("/user")
        assert other.requests == []
        assert TOKEN not in e.value.causa and e.value.status == 301


def test_u790_same_host_redirect_is_followed_with_token(gh):
    gh.redirect_to = gh.url + "/user"
    c = make(gh)
    assert c.get("/repos/acme/widgets").data["login"] == "bot"
    assert gh.requests[-1].path.endswith("/user") and gh.requests[-1].headers["authorization"].endswith(TOKEN)


def test_u791_write_redirect_is_never_followed(gh):
    gh.redirect_to = gh.url + "/x"
    gh.inject(301, times=1, method="POST", headers={"Location": gh.url + "/x"})
    c = make(gh)
    with pytest.raises(VcsError, match="moved"):
        c.post("/repos/acme/widgets/issues", {"title": "t"})
    assert len(gh.requests) == 1


def test_u792_writes_keep_one_second_apart(gh):
    now = [100.0]
    c = make(gh)
    c._clock = lambda: now[0]
    c.post("/repos/acme/widgets/issues", {"title": "a"})
    now[0] += 0.25
    c.post("/repos/acme/widgets/issues", {"title": "b"})
    assert c.sleeps == [pytest.approx(0.75)]
    now[0] += 5
    c.post("/repos/acme/widgets/issues", {"title": "c"})
    assert len(c.sleeps) == 1


def test_u793_pagination_stops_on_short_page(gh):
    gh.page_size = 100
    for i in range(130):
        gh.pulls[1000 + i] = {"number": 1000 + i, "title": "t", "body": "", "state": "open", "head": "b", "base": "main", "draft": False}
    c = make(gh)
    items, cut = c.paged("/repos/acme/widgets/pulls", {"state": "open"})
    assert len(items) == 130 and cut is False
    assert [r.query["page"] for r in gh.requests] == ["1", "2"]


def test_u794_pagination_is_capped_at_ten_pages(gh):
    for i in range(1100):
        gh.pulls[2000 + i] = {"number": 2000 + i, "title": "t", "body": "", "state": "open", "head": "b", "base": "main", "draft": False}
    c = make(gh)
    items, cut = c.paged("/repos/acme/widgets/pulls")
    assert len(items) == 1000 and cut is True and len(gh.requests) == 10


def test_u795_timeout_is_a_clear_error_and_retried_for_reads(gh):
    import socket
    import threading
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    c = make(gh, api_url=f"http://127.0.0.1:{srv.getsockname()[1]}", timeout=1)
    try:
        with pytest.raises(VcsError, match="did not answer") as e:
            c.get("/user")
        assert c.sleeps == [1.0, 2.0] and "timeout" in e.value.causa
    finally:
        srv.close()


def test_u796_connection_refused_is_reported(gh):
    c = make(gh, api_url="http://127.0.0.1:1/api/v3")
    with pytest.raises(VcsError, match="cannot reach"):
        c.get("/user")


def test_u797_tls_failure_suggests_ca_file(gh, monkeypatch):
    c = make(gh)

    def boom(*a, **k):
        raise client_mod.urllib.error.URLError(ssl.SSLCertVerificationError("certificate verify failed"))

    monkeypatch.setattr(c._opener, "open", boom)
    with pytest.raises(VcsError, match="TLS") as e:
        c.get("/user")
    assert "ca_file" in e.value.rimedio and len(gh.requests) == 0


def test_u798_https_context_is_verifying(gh):
    with FakeVcs("github") as f:
        c = client_mod.Client(VcsSettings(slug="p", provider="github", api_url="https://api.github.com", repo="a/b",
                                          default_branch="", mode="read", labels=(), sync_tasks=False, ca_file="",
                                          timeout=1, token_env="X", token="t"))
        https = [h for h in c._opener.handlers if h.__class__.__name__ == "HTTPSHandler"][0]
        ctx = https._context
        assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True


def test_u799_netguard_sees_no_socket_for_construction(monkeypatch, gh):
    guard = netguard.install(monkeypatch)
    make(gh)
    assert guard.sockets_opened == 0


def test_u800_gitlab_diffs_pagination_params(gl):
    c = make(gl, provider="gitlab")
    c.paged("/projects/acme%2Fwidgets/issues")
    assert gl.requests[-1].query["per_page"] == "100"


def test_u801_write_is_not_retried_on_a_connection_error(gh):
    c = make(gh, api_url="http://127.0.0.1:1/api/v3")
    with pytest.raises(VcsError, match="cannot reach"):
        c.post("/repos/acme/widgets/issues", {"title": "t"})
    assert c.sleeps == []
