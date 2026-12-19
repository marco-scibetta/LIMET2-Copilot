"""T94 - VCS settings and token rules (U757…U776)."""

from __future__ import annotations

import pytest

from limet2 import home as home_mod
from limet2 import registry, secrets as secrets_mod
from limet2.vcs import settings

ENV_NAMES = ("LIMET2_GITHUB_TOKEN", "LIMET2_GITLAB_TOKEN", "MY_TOKEN", "GH_TOKEN", "GITHUB_TOKEN",
             "COPILOT_GITHUB_TOKEN", "LIMET2_VCS__P__TOKEN")


@pytest.fixture
def env(tmp_path, monkeypatch):
    for n in ENV_NAMES:
        monkeypatch.delenv(n, raising=False)
    home = tmp_path / "home"
    home_mod.ensure_dirs(home_mod.paths(home))
    root = tmp_path / "root"
    root.mkdir()

    class E:
        pass

    e = E()
    e.home, e.root = home, root

    def add(**vcs):
        registry.add(home, {"name": "p", "root": str(root), "vcs": {"enabled": True, "repo": "acme/widgets", **vcs}})

    e.add = add
    e.monkeypatch = monkeypatch
    return e


def test_u757_disabled_by_default_is_an_error(env):
    registry.add(env.home, {"name": "p", "root": str(env.root)})
    with pytest.raises(settings.VcsError, match="disabled"):
        settings.load(env.home, "p")


def test_u758_unknown_project(env):
    with pytest.raises(settings.VcsError, match="not registered"):
        settings.load(env.home, "zzz")


def test_u759_github_defaults(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "tok")
    env.add()
    s = settings.load(env.home, "p")
    assert (s.api_url, s.family, s.mode, s.timeout, s.can_write) == ("https://api.github.com", "github", "read", 20, False)
    assert s.token == "tok" and s.labels == ("bug",)


def test_u760_gitlab_gets_its_own_api_and_token_env(env):
    env.monkeypatch.setenv("LIMET2_GITLAB_TOKEN", "gl")
    env.add(provider="gitlab")
    s = settings.load(env.home, "p")
    assert s.api_url == "https://gitlab.com/api/v4" and s.token_env == "LIMET2_GITLAB_TOKEN" and s.token == "gl"


def test_u761_user_chosen_token_env_is_respected_for_gitlab(env):
    env.monkeypatch.setenv("MY_TOKEN", "mine")
    env.add(provider="gitlab", token_env="MY_TOKEN")
    assert settings.load(env.home, "p").token == "mine"


def test_u762_bare_host_gets_the_api_path(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(provider="github-enterprise", api_url="https://ghe.corp.example/")
    assert settings.load(env.home, "p").api_url == "https://ghe.corp.example/api/v3"


def test_u763_gitlab_self_managed_bare_host(env):
    env.monkeypatch.setenv("LIMET2_GITLAB_TOKEN", "t")
    env.add(provider="gitlab-self-managed", api_url="https://git.corp.example")
    assert settings.load(env.home, "p").api_url == "https://git.corp.example/api/v4"


def test_u764_self_hosted_requires_api_url(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(provider="github-enterprise")
    with pytest.raises(settings.VcsError, match="required"):
        settings.load(env.home, "p")


@pytest.mark.parametrize("url", ["http://api.github.com", "http://10.0.0.5/api", "ftp://x.example", "api.github.com"])
def test_u765_http_and_odd_urls_are_refused_for_remote_hosts(env, url):
    with pytest.raises(settings.VcsError, match="https"):
        settings.check_url(url)


@pytest.mark.parametrize("url", ["https://api.github.com", "http://127.0.0.1:9/api/v3", "http://localhost:80", "http://[::1]:8/x"])
def test_u766_https_and_loopback_http_are_accepted(url):
    settings.check_url(url)


def test_u767_http_to_a_remote_host_is_refused_at_load(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(provider="github-enterprise", api_url="http://ghe.corp.example")
    with pytest.raises(settings.VcsError, match="https"):
        settings.load(env.home, "p")


@pytest.mark.parametrize("name", ["GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN"])
def test_u768_login_variables_cannot_be_token_env(env, name):
    env.monkeypatch.setenv(name, "x")
    env.add(token_env=name)
    with pytest.raises(settings.VcsError, match="cannot be"):
        settings.load(env.home, "p")
    assert settings.token_env_warning(name) and settings.token_env_warning("LIMET2_GITHUB_TOKEN") is None


def test_u769_environment_wins_over_the_file(env):
    env.add()
    secrets_mod.set(env.home, "vcs.p.token", "from-file")
    assert settings.load(env.home, "p").token == "from-file"
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "from-env")
    assert settings.load(env.home, "p").token == "from-env"


def test_u770_missing_token_is_an_error_but_optional_for_checks(env):
    env.add()
    with pytest.raises(settings.VcsError, match="token") as e:
        settings.load(env.home, "p")
    assert "LIMET2_GITHUB_TOKEN" in e.value.rimedio
    assert settings.load(env.home, "p", need_token=False).token == ""


def test_u771_repo_must_be_owner_slash_name(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(repo="widgets")
    with pytest.raises(settings.VcsError, match="vcs.repo"):
        settings.load(env.home, "p")


def test_u772_token_is_not_in_repr(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "super-secret-value")
    env.add()
    assert "super-secret-value" not in repr(settings.load(env.home, "p"))


def test_u773_missing_ca_file_is_an_error(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(ca_file=str(env.root / "nope.pem"))
    with pytest.raises(settings.VcsError, match="ca_file"):
        settings.load(env.home, "p")


def test_u774_write_mode_and_flags(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    env.add(mode="write", sync_tasks=True, timeout_seconds=7, default_branch="dev")
    s = settings.load(env.home, "p")
    assert (s.can_write, s.sync_tasks, s.timeout, s.default_branch) == (True, True, 7, "dev")


def test_u775_flat_keys_are_read_too(env):
    env.monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "t")
    entry = {"vcs.enabled": True, "vcs.repo": "a/b", "vcs.mode": "write"}
    s = settings.from_entry(env.home, "p", entry)
    assert s.repo == "a/b" and s.can_write


def test_u776_enabled_must_be_exactly_true(env):
    with pytest.raises(settings.VcsError, match="disabled"):
        settings.from_entry(env.home, "p", {"vcs": {"enabled": "yes", "repo": "a/b"}})
