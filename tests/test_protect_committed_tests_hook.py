"""The Claude Code hook that stops an AI assistant editing a committed test (CLAUDE.md rule)."""

import json
import os
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "protect_committed_tests.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _repo_with_committed_test(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_old.py").write_text("def test_x() -> None: ...\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "test: old")
    return tmp_path


def _run_hook(repo: Path, tool_name: str, file_path: str) -> subprocess.CompletedProcess[str]:
    payload = {"tool_name": tool_name, "tool_input": {"file_path": file_path}}
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_given_a_committed_test_when_claude_edits_it_then_the_edit_is_blocked(
    tmp_path: Path,
) -> None:
    repo = _repo_with_committed_test(tmp_path)
    result = _run_hook(repo, "Edit", str(repo / "tests" / "test_old.py"))
    assert result.returncode == 2
    assert "committed test" in result.stderr


def test_given_a_committed_test_when_claude_overwrites_it_by_relative_path_then_it_is_blocked(
    tmp_path: Path,
) -> None:
    repo = _repo_with_committed_test(tmp_path)
    result = _run_hook(repo, "Write", "tests/test_old.py")
    assert result.returncode == 2


def test_given_a_new_uncommitted_test_when_claude_writes_it_then_the_edit_is_allowed(
    tmp_path: Path,
) -> None:
    repo = _repo_with_committed_test(tmp_path)
    result = _run_hook(repo, "Write", str(repo / "tests" / "test_new.py"))
    assert result.returncode == 0


def test_given_application_code_when_claude_edits_it_then_the_edit_is_allowed(
    tmp_path: Path,
) -> None:
    repo = _repo_with_committed_test(tmp_path)
    (repo / "app.py").write_text("x = 1\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: app")
    result = _run_hook(repo, "Edit", str(repo / "app.py"))
    assert result.returncode == 0
