"""Tests for the PreToolUse hook in .claude/hooks/block_push.py."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "block_push.py"


def run_hook(command: str, repo: Path) -> int:
    payload = json.dumps({"tool_input": {"command": command}})
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=payload,
        text=True,
        cwd=repo,
        capture_output=True,
        check=False,
    ).returncode


def make_repo(path: Path, branch: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    subprocess.run(
        ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t"]
        + ["commit", "-q", "--allow-empty", "-m", "init"],
        check=True,
    )
    return path


@pytest.fixture(scope="module")
def feature_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_repo(tmp_path_factory.mktemp("feature"), "feat/x")


@pytest.fixture(scope="module")
def main_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_repo(tmp_path_factory.mktemp("main"), "main")


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push origin HEAD:main",
        "git push -u origin feat/x:refs/heads/main",
        "git push origin :main",
        "git push --delete origin main",
        "git push --all",
        "git push --mirror",
        "git push --force",
        "git push -f origin feat/x",
        "git push -uf origin feat/x",
        "git push --force-with-lease origin feat/x",
        "git push origin +feat/x",
        "git -C . push origin main",
        "git commit -m x && git push origin main",
        "git status\ngit push origin main",
        "git switch main && git push",
        'bash -c "git push origin main"',
        "git push origin main 2>&1 | tail -1",
        "echo 'unbalanced && git push origin main",
    ],
)
def test_blocked_on_feature_branch(command: str, feature_repo: Path) -> None:
    assert run_hook(command, feature_repo) == 2


@pytest.mark.parametrize(
    "command",
    [
        "gh pr create --fill --base main --head feat/x",
        "git push -u origin feat/x && gh pr create --fill --base main",
        "git switch main",
        "git pull origin main",
        "git log main..HEAD",
        "git push",
        "git push -u origin feat/x",
        "git push origin fix/main-menu",
        'git commit -m "never git push origin main" && git push',
        "git push -u origin feat/x 2>&1; git log main..HEAD",
        "grep -f patterns.txt x && git push",
    ],
)
def test_allowed_on_feature_branch(command: str, feature_repo: Path) -> None:
    assert run_hook(command, feature_repo) == 0


@pytest.mark.parametrize(
    "command", ["git push", "git push origin HEAD", "git push -u origin feat/x"]
)
def test_push_blocked_on_main(command: str, main_repo: Path) -> None:
    assert run_hook(command, main_repo) == 2


@pytest.mark.parametrize("command", ["git pull origin main", "git log main..HEAD"])
def test_other_git_commands_allowed_on_main(command: str, main_repo: Path) -> None:
    assert run_hook(command, main_repo) == 0
