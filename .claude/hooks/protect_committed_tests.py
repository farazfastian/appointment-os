"""Claude Code PreToolUse hook: block edits to tests that are already committed.

CLAUDE.md says never edit a committed test to make code pass. This hook enforces it for
Claude's file tools (Edit, Write, MultiEdit, NotebookEdit). New, uncommitted test files can
still be written, so test-first work is unaffected. If a committed test is genuinely wrong,
Claude says why and the owner fixes it in its own commit.

Exit 2 blocks the tool call; Claude sees the stderr message. Standard library only.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

TEST_DIRS = ("tests",)


def _is_committed(repo: Path, relative: Path) -> bool:
    result = subprocess.run(
        ["git", "cat-file", "-e", f"HEAD:{relative.as_posix()}"],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def main() -> int:
    payload = json.load(sys.stdin)
    tool_input = payload.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return 0

    repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    path = Path(raw)
    if not path.is_absolute():
        path = repo / path
    try:
        relative = path.resolve().relative_to(repo)
    except ValueError:
        return 0  # outside the repo

    if relative.parts[:1] and relative.parts[0] in TEST_DIRS and _is_committed(repo, relative):
        print(
            f"Blocked: {relative} is a committed test. CLAUDE.md: never edit a committed test "
            "to make code pass. If the test itself is wrong, explain why to the owner and "
            "propose the fix as its own commit for them to make.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
