"""T33: guardrail rules and command analysis (U210…U252)."""

import json

import pytest

from limet2 import guardrail as g


def _deny(command, tool="bash"):
    return g.decide(tool, {"command": command})


BUILD = [
    "./mvnw clean package", "mvn test", "gradle build", "npm test", "npm run build", "pnpm test", "pytest -q",
    "python -m pytest tests", "python3 -m unittest", "cargo test", "go test ./...", "npx jest", "dotnet test",
    "bash scripts/run-tests.sh", "yarn run test", "make build", "C:\\tools\\gradlew.bat test", "py -m pytest",
]
PERSIST = [
    "git commit -m x", "git push", "git -C x push", "git -c k=v commit", "git --no-pager commit", '"git" push',
    "gh pr merge 5", "glab mr merge 3", "git rebase main", "git merge x", "kubectl apply -f x.yaml",
    "terraform apply", "migrate up", "deploy", "flyway migrate", "python manage.py migrate",
]
DESTRUCTIVE = [
    "git reset --hard", "git clean -fd", "git checkout .", "git checkout -- a.py", "git restore .",
    "git branch -D x", "git stash clear", "git stash drop", "rm -v -rf x", "rm --recursive x", "rm -f x", "rm -R x",
]
POWERSHELL = ["Remove-Item -Recurse -Force x", "rd /s x", "del /s x", "Remove-Item -Force x", "remove-item x -recurse"]
ALLOWED = [
    "cat deploy.yaml", "pip show pytest", 'echo "git push"', "git status", "git log", "git diff", "rm file.txt",
    "git stash list", "ls", "echo mvn", "cat pytest.ini", "git checkout main", "git reset", "git branch -d x",
    "npm install", "npm run lint", "python script.py", "dotnet --version", "Remove-Item x", "rm -LiteralPath x",
    "git commit-tree x", "echo a 2>&1", "git log && ls", "gh pr view 3", "terraform plan", "make", "kubectl get pods",
    "flyway migrations", "flyway info-deploy", "heroku deployments",
]


@pytest.mark.parametrize("command", BUILD)
def test_build_test_bloccati(command):
    assert _deny(command)["permissionDecision"] == "deny"
    assert g.evaluate(command) == g.RULE_BUILD


@pytest.mark.parametrize("command", PERSIST)
def test_effetti_persistenti_bloccati(command):
    assert g.evaluate(command) == g.RULE_PERSIST


@pytest.mark.parametrize("command", DESTRUCTIVE)
def test_distruttivi_bloccati(command):
    assert g.evaluate(command) == g.RULE_DESTRUCTIVE


@pytest.mark.parametrize("command", POWERSHELL)
def test_powershell_bloccati(command):
    assert _deny(command, tool="powershell")["permissionDecision"] == "deny"


@pytest.mark.parametrize("command", ALLOWED)
def test_falsi_positivi_consentiti(command):
    assert _deny(command) is None


def test_deny_solo_per_regola_mai_per_crash(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("bug")

    monkeypatch.setattr(g, "_analyze", boom)
    assert g.decide("bash", {"command": "git push"}) is None


@pytest.mark.parametrize(
    "command",
    ['bash -c "git push"', "sh -c 'git push'", 'cmd /c "git push"', 'powershell -NoProfile -Command "git push"'],
)
def test_wrapper_aperti(command):
    assert g.evaluate(command) == g.RULE_PERSIST


def test_wrapper_annidato_profondita():
    assert g.evaluate("sh -c \"bash -c 'git push'\"") == g.RULE_PERSIST
    # unquoted cmd wrappers nest without escaping: 3 levels are analyzed, the 4th is beyond MAX_DEPTH
    assert g.evaluate("cmd /c cmd /c cmd /c git push") == g.RULE_PERSIST
    assert g.evaluate("cmd /c cmd /c cmd /c cmd /c git push") is None


def test_wrapper_powershell_command():
    assert g.evaluate('pwsh -c "git commit -m x"') == g.RULE_PERSIST
    assert g.evaluate('pwsh -EncodedCommand ZwBpAHQA') is None


def test_wrapper_senza_comando_consentito():
    assert g.evaluate("bash script.sh") is None
    assert g.evaluate("bash -c") is None


@pytest.mark.parametrize("command", ["echo a; git push", "a && git push", "a | git push", "a || git push", "a\ngit push", "a & git push"])
def test_separatori(command):
    assert g.evaluate(command) == g.RULE_PERSIST


def test_separatori_nelle_virgolette_non_dividono():
    assert g.evaluate('echo "a; git push"') is None
    assert g.evaluate("echo 'a && mvn test'") is None


@pytest.mark.parametrize("command", ["FOO=1 /usr/bin/git push", "git.exe push", "sudo git push", "env A=1 git push"])
def test_env_e_percorso_eseguibile(command):
    assert g.evaluate(command) == g.RULE_PERSIST


def test_percorso_windows_con_virgolette():
    assert g.evaluate('"C:\\Program Files\\Git\\bin\\git.exe" push') == g.RULE_PERSIST


@pytest.mark.parametrize("command", ["", "   ", None, 42, ["git", "push"]])
def test_comando_vuoto_o_non_stringa(command):
    assert g.evaluate(command) is None
    assert g.decide("bash", {"command": command}) is None


def test_tool_non_shell_o_args_invalidi():
    assert g.decide("edit", {"command": "git push"}) is None
    assert g.decide(None, {"command": "git push"}) is None
    assert g.decide("bash", None) is None
    assert g.decide("bash", "not json") is None
    assert g.decide("Bash", {"command": "git push"}) is not None


def test_toolargs_come_stringa_json():
    assert g.decide("bash", json.dumps({"command": "git push"})) is not None


def test_messaggio_indica_regola_e_alternativa():
    for command, rule in (("git push", g.RULE_PERSIST), ("pytest", g.RULE_BUILD), ("git clean -fd", g.RULE_DESTRUCTIVE)):
        out = _deny(command)
        assert set(out) == {"permissionDecision", "permissionDecisionReason"}
        assert out["permissionDecision"] == "deny"
        reason = out["permissionDecisionReason"]
        assert reason.startswith(f"LIMET: {rule} — ")
        assert "`!`" in reason
    assert "allow" not in json.dumps(_deny("git push")).replace("permissionDecision", "")

CLOSE = ["gh pr close 5", "gh issue close 5", "glab mr close 3", "glab issue close 3", "gh pr close 5 --delete-branch"]
VCS_APPLY = [
    "python scripts/limet.py vcs apply --yes p-0123456789ab", "py limet.py vcs apply --yes p-1", "./limet vcs apply --yes x",
    "python C:\\plugin\\scripts\\limet.py --x vcs apply --yes p-1", 'bash -c "python limet.py vcs apply --yes p-1"',
    "FOO=1 python limet.py vcs apply --yes p-1",
]
VCS_READS = [
    "python limet.py vcs test", "python limet.py vcs issue-create --title x", "python limet.py vcs detect",
    "python limet.py status", "echo vcs apply", "python other.py vcs apply --yes x", "python limet.py vcs",
]


@pytest.mark.parametrize("command", CLOSE)
def test_u878_close_di_issue_e_pr_sono_persistenti(command):
    assert g.evaluate(command) == g.RULE_PERSIST
    assert _deny(command)["permissionDecision"] == "deny"


@pytest.mark.parametrize("command", VCS_APPLY)
def test_u879_vcs_apply_chiede_conferma_e_non_blocca(command):
    assert g.evaluate(command) == g.RULE_VCS_APPLY
    out = _deny(command)
    assert out["permissionDecision"] == "ask" and "anteprima" in out["permissionDecisionReason"]


@pytest.mark.parametrize("command", VCS_READS)
def test_u880_altre_operazioni_vcs_restano_silenziose(command):
    assert g.evaluate(command) is None and _deny(command) is None
