"""CLI routing for the playground lifecycle (T132, U961)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from limet2 import cli, playground as pg


def test_playground_is_a_local_command(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(pg, "cli_main", lambda args, cwd: seen.append((args, cwd)) or 0)
    assert "playground" in cli.LOCAL_COMMANDS and "playground" not in cli.VENV_COMMANDS
    assert cli.main(["playground", "reset"], cwd=tmp_path) == 0
    assert seen == [(["reset"], tmp_path)]


def test_init_uses_main_installation_venv_and_sanitized_env(monkeypatch, tmp_path):
    main = tmp_path / "main-home"
    python = main / "venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_text("", encoding="utf-8")
    seen = []
    monkeypatch.setattr(pg, "_resolve_main_home", lambda env: main)
    from limet2 import launcher

    monkeypatch.setattr(launcher, "venv_python", lambda paths: python)
    monkeypatch.setattr(
        pg.subprocess,
        "run",
        lambda command, **kwargs: seen.append((command, kwargs)) or SimpleNamespace(returncode=0),
    )
    monkeypatch.setenv("LIMET2_HOME", str(main))
    monkeypatch.setenv("LIMET2_INFRA__QDRANT__URL", "http://127.0.0.1:6333")
    monkeypatch.setenv(pg.SESSION_ENV, "old")
    monkeypatch.setenv(pg.SESSION_ID_ENV, "old-id")
    assert pg.cli_main(["init", "--confirm-model-download"], tmp_path) == 0
    [(command, kwargs)] = seen
    assert command == [
        str(python),
        "-m",
        "limet2.playground",
        "--internal",
        "init",
        "--confirm-model-download",
    ]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["env"]["LIMET2_HOME"] == str(main)
    assert "LIMET2_INFRA__QDRANT__URL" not in kwargs["env"]
    assert pg.SESSION_ENV not in kwargs["env"]
    assert pg.SESSION_ID_ENV not in kwargs["env"]


def test_remove_is_local_and_does_not_require_venv(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(pg, "default_home", lambda: tmp_path / "playground")
    monkeypatch.setattr(
        pg,
        "remove_playground",
        lambda home, main_home=None, confirmed=False: calls.append((home, confirmed)) or True,
    )
    assert pg.cli_main(["remove", "--yes"], tmp_path) == 0
    assert calls == [(tmp_path / "playground", True)]


def test_remove_without_tty_requires_yes(monkeypatch, tmp_path):
    monkeypatch.setattr(pg, "default_home", lambda: tmp_path / "playground")
    monkeypatch.setattr(pg.sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(pg.sys.stdout, "isatty", lambda: False)
    assert pg.cli_main(["remove"], tmp_path) == 1


def test_internal_init_uses_main_home_plugin_and_samples(monkeypatch, tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    seen = []
    from limet2 import home as home_mod

    monkeypatch.setattr(home_mod, "resolve", lambda: main)
    monkeypatch.setattr(home_mod, "PLUGIN_DIR", plugin)
    monkeypatch.setattr(
        pg,
        "init_playground",
        lambda main_home, plugin_dir, sample_root, **kwargs: seen.append(
            (main_home, plugin_dir, sample_root, kwargs)
        ),
    )
    assert pg.internal_main(["init", "--confirm-model-download"]) == 0
    assert seen == [
        (
            main,
            plugin,
            plugin / "playground",
            {"confirm_model_download": True},
        )
    ]


def test_internal_remove_is_available_only_with_explicit_job_consent(
    monkeypatch, tmp_path
):
    main = tmp_path / "main"
    main.mkdir()
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    from limet2 import home as home_mod

    monkeypatch.setattr(home_mod, "resolve", lambda: main)
    monkeypatch.setattr(home_mod, "PLUGIN_DIR", plugin)
    monkeypatch.setattr(pg, "default_home", lambda: tmp_path / "playground")
    calls = []
    monkeypatch.setattr(
        pg,
        "remove_playground",
        lambda home, main_home=None, confirmed=False: calls.append(
            (home, main_home, confirmed)
        )
        or True,
    )
    assert pg.internal_main(["remove"]) == 1
    assert calls == []
    assert pg.internal_main(["remove", "--yes"]) == 0
    assert calls == [(tmp_path / "playground", main, True)]
